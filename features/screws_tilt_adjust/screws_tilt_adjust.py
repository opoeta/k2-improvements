# Helper script to adjust bed screws tilt using Z probe
#
# Copyright (C) 2019  Rui Caridade <rui.mcbc@gmail.com>
# Copyright (C) 2021  Matthew Lloyd <github@matthewlloyd.net>
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import math
from . import probe

def _acao_pt(sign, full_turns, minutes):
    # Traduz o ajuste para graus (exibido no dialog do Fluidd)
    m = int(minutes)
    tot = full_turns * 60 + m
    # Regra UNICA (igual a Central e ao _RELATORIO_PARAFUSOS): <=3 min OK,
    # 4-5 no limite (zona morta, nao gire), >=6 girar
    if tot <= 3:
        return "OK"
    if tot <= 5:
        return "NO LIMITE - nao gire"
    # A instrucao inequivoca vem da MEDICAO, nao de sentido: sign=CW => canto
    # probado abaixo da base => SUBIR; sign=CCW => acima => DESCER. Sentido
    # fisico (Klipper Config_Reference, screw_thread CW-M4): CW/horario diminui
    # o gap = mesa sobe, visto DE CIMA (PR Klipper #4658; por baixo o giro
    # aparente inverte). A Central mostra o sentido como dica secundaria.
    acao = "SUBIR" if sign == "CW" else "DESCER"
    graus = m * 6
    if full_turns > 0:
        qtd = "%d volta(s)" % full_turns + (" + %d\xb0" % graus if graus > 0 else "")
    else:
        qtd = "%d\xb0" % graus
    return "%s %s" % (acao, qtd)


class ScrewsTiltAdjust:
    def __init__(self, config):
        self.config = config
        self.printer = config.get_printer()
        self.screws = []
        self.results = []
        self.max_diff = None
        self.max_diff_error = False
        # hora (reactor.monotonic) da ultima medicao: a Central calcula a idade
        # com o eventtime da resposta do Moonraker (mesmo relogio)
        self.measured_at = None
        # Read config
        for i in range(99):
            prefix = "screw%d" % (i + 1,)
            if config.get(prefix, None) is None:
                break
            screw_coord = config.getfloatlist(prefix, count=2)
            screw_name = "screw at %.3f,%.3f" % screw_coord
            screw_name = config.get(prefix + "_name", screw_name)
            self.screws.append((screw_coord, screw_name))
        if len(self.screws) < 3:
            raise config.error("screws_tilt_adjust: Must have "
                               "at least three screws")
        self.threads = {'CW-M3': 0, 'CCW-M3': 1, 'CW-M4': 2, 'CCW-M4': 3,
                        'CW-M5': 4, 'CCW-M5': 5, 'CW-M6': 6, 'CCW-M6': 7}
        self.thread = config.getchoice('screw_thread', self.threads,
                                       default='CW-M3')
        # Initialize ProbePointsHelper
        points = [coord for coord, name in self.screws]
        self.probe_helper = probe.ProbePointsHelper(self.config,
                                                    self.probe_finalize,
                                                    default_points=points)
        self.probe_helper.minimum_points(3)
        # Register command
        self.gcode = self.printer.lookup_object('gcode')
        self.gcode.register_command("SCREWS_TILT_CALCULATE",
                                    self.cmd_SCREWS_TILT_CALCULATE,
                                    desc=self.cmd_SCREWS_TILT_CALCULATE_help)
    cmd_SCREWS_TILT_CALCULATE_help = "Tool to help adjust bed leveling " \
                                     "screws by calculating the number " \
                                     "of turns to level it."

    def cmd_SCREWS_TILT_CALCULATE(self, gcmd):
        self.max_diff = gcmd.get_float("MAX_DEVIATION", None)
        # Option to force all turns to be in the given direction (CW or CCW)
        direction = gcmd.get("DIRECTION", default=None)
        if direction is not None:
            direction = direction.upper()
            if direction not in ('CW', 'CCW'):
                raise gcmd.error(
                    "Error on '%s': DIRECTION must be either CW or CCW" % (
                        gcmd.get_commandline(),))
        self.direction = direction
        # Multi-toque por ponto (pedido do Israel: 3 toques + mediana, como a
        # Bambu). O prtouch_v3 da K2 expoe os params padrao de sonda
        # (samples/samples_result - confirmado no dump da config, jul/2026).
        # Sobrescrevemos SO durante esta medicao (escopo do calibrador de
        # parafusos) e restauramos depois, pra NAO deixar o G28/mesh de toda
        # impressao 3x mais lento.
        restaura = self._aplica_samples(gcmd)
        try:
            self.probe_helper.start_probe(gcmd)
        finally:
            for obj, attr, val in restaura:
                try:
                    setattr(obj, attr, val)
                except Exception:
                    pass

    def _aplica_samples(self, gcmd):
        # Le SAMPLES/SAMPLES_RESULT e aplica nos objetos de sonda que expuserem
        # esses atributos (ProbeSessionHelper no Klipper novo, ou o proprio
        # objeto probe no antigo; tenta 'probe' e 'prtouch_v3'). Retorna a lista
        # (obj, attr, valor_antigo) pra restaurar. Se nada expuser, loga e segue
        # (a medicao ainda funciona; a Central tem o multi-passe como rede).
        n = gcmd.get_int("SAMPLES", None, minval=1, maxval=10)
        res = gcmd.get("SAMPLES_RESULT", None)
        # recuo entre toques: menor = toques CURTOS e rapidos (estilo Bambu)
        retr = gcmd.get_float("SAMPLE_RETRACT_DIST", None, above=0.)
        if n is None and res is None and retr is None:
            return []
        alvos = []
        for nome in ('probe', 'prtouch_v3'):
            obj = self.printer.lookup_object(nome, None)
            if obj is None:
                continue
            alvos.append(obj)
            sess = getattr(obj, 'probe_session', None)
            if sess is not None:
                alvos.append(sess)
        restaura = []
        for obj in alvos:
            if n is not None and hasattr(obj, 'sample_count'):
                restaura.append((obj, 'sample_count', obj.sample_count))
                obj.sample_count = n
            if res is not None and hasattr(obj, 'samples_result'):
                restaura.append((obj, 'samples_result', obj.samples_result))
                obj.samples_result = res
            if retr is not None and hasattr(obj, 'sample_retract_dist'):
                restaura.append((obj, 'sample_retract_dist',
                                 obj.sample_retract_dist))
                obj.sample_retract_dist = retr
        if restaura:
            self.gcode.respond_info(
                "[NIVELA] amostras por ponto: %s (%s), recuo %smm"
                % (n if n is not None else '-', res or 'padrao',
                   retr if retr is not None else '-'))
        else:
            self.gcode.respond_info(
                "[NIVELA] aviso: a sonda nao expos 'samples' - multi-toque nao "
                "aplicado (a Central ainda usa o multi-passe/mediana)")
        return restaura

    def get_status(self, eventtime):
        return {'error': self.max_diff_error,
            'max_deviation': self.max_diff,
            'results': self.results,
            'measured_at': self.measured_at}

    def probe_finalize(self, offsets, positions):
        self.results = {}
        self.max_diff_error = False
        self.measured_at = self.printer.get_reactor().monotonic()
        # Factors used for CW-M3, CCW-M3, CW-M4, CCW-M4, CW-M5, CCW-M5, CW-M6
        #and CCW-M6
        threads_factor = {0: 0.5, 1: 0.5, 2: 0.7, 3: 0.7, 4: 0.8, 5: 0.8,
        6: 1.0, 7: 1.0}
        is_clockwise_thread = (self.thread & 1) == 0
        screw_diff = []
        # Process the read Z values
        if self.direction is not None:
            # Lowest or highest screw is the base position used for comparison
            use_max = ((is_clockwise_thread and self.direction == 'CW')
                    or (not is_clockwise_thread and self.direction == 'CCW'))
            min_or_max = max if use_max else min
            i_base, z_base = min_or_max(
                enumerate([pos[2] for pos in positions]), key=lambda v: v[1])
        else:
            # First screw is the base position used for comparison
            i_base, z_base = 0, positions[0][2]
        # Provide the user some information on how to read the results
        self.gcode.respond_info("01:20 means 1 full turn and 20 minutes, "
                                "CW=clockwise, CCW=counter-clockwise")
        for i, screw in enumerate(self.screws):
            z = positions[i][2]
            coord, name = screw
            if i == i_base:
                # Show the results
                self.gcode.respond_info(
                    "%s : x=%.1f, y=%.1f, z=%.5f" %
                    (name + ' (base)', coord[0], coord[1], z))
                sign = "CW" if is_clockwise_thread else "CCW"
                self.results["screw%d" % (i + 1,)] = {'z': z, 'sign': sign,
                    'adjust': 'BASE', 'adjust_raw': '00:00', 'is_base': True}
            else:
                # Calculate how knob must be adjusted for other positions
                diff = z_base - z
                screw_diff.append(abs(diff))
                if abs(diff) < 0.001:
                    adjust = 0
                else:
                    adjust = diff / threads_factor.get(self.thread, 0.5)
                if is_clockwise_thread:
                    sign = "CW" if adjust >= 0 else "CCW"
                else:
                    sign = "CCW" if adjust >= 0 else "CW"
                adjust = abs(adjust)
                full_turns = math.trunc(adjust)
                decimal_part = adjust - full_turns
                minutes = round(decimal_part * 60, 0)
                # Show the results
                acao = _acao_pt(sign, full_turns, minutes)
                self.gcode.respond_info(
                    "%s : x=%.1f, y=%.1f, z=%.5f : %s (%s %02d:%02d)" %
                    (name, coord[0], coord[1], z, acao, sign,
                     full_turns, minutes))
                self.results["screw%d" % (i + 1,)] = {'z': z, 'sign': sign,
                    'adjust': acao,
                    'adjust_raw': "%02d:%02d" % (full_turns, minutes),
                    'is_base': False}
        if self.max_diff and any((d > self.max_diff) for d in screw_diff):
            self.max_diff_error = True
            raise self.gcode.error(
                "bed level exceeds configured limits ({}mm)! " \
                "Adjust screws and restart print.".format(self.max_diff))

def load_config(config):
    return ScrewsTiltAdjust(config)
