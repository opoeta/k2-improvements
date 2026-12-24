# K2 mesh scale: BED_MESH_SCALE FACTOR=0.0..1.0
#
# REFUTADO em 08/12/2026: a mesa e abaulada de verdade (medido com paquimetro). Use a
# malha a 100% (mesh_scale ausente). O texto abaixo e a hipotese antiga, de nov/2026.
#
# A celula de carga do bico (PR Touch) mede uma parabola de curvatura da mesa
# centrada no meio (meio de borda ~ -0.33 mm, canto ~ -0.65 mm) MUITO maior que a
# curvatura real: testes de 9 quadrados sem mesh (nov/2026) mostraram os cantos
# precisando de ~0.10-0.25 mm, e os meios de borda ja imprimindo bem. O mesh
# completo sobre-corrige as bordas (peca perto da borda: bico perto demais).
# Este comando multiplica o mesh ATIVO por FACTOR (em torno de 0 = a referencia do
# G28 Z no centro) e o reconstroi pelo mesmo caminho do load_profile do bed_mesh.
#
# Opera no mesh ativo: chamado 2x escala 2x. O START_PRINT chama 1x por impressao,
# logo depois de medir/carregar o mesh (so se mesh_scale < 1.0 no k2_vars.cfg).
#
# TRIM="v,v,..." (25 valores, linhas = Y crescente, colunas = X crescente, grade
# 5x5 em coordenadas ABSOLUTAS da mesa de TRIM_MIN a TRIM_MAX mm) soma uma correcao
# fixa (mm) ao mesh ja escalado, interpolada bilinear nas coordenadas de cada no
# (fora da grade: trava na borda). Vem da medicao fisica de pastilhas (nov/2026): o
# PR Touch erra de forma NAO uniforme em relacao ao gap real (centro/anel x cantos).
#
# SAVE=<perfil> (opcional) grava o mesh ATIVO resultante nesse perfil (so na sessao,
# como o BED_MESH_CALIBRATE; o SAVE_CONFIG e que persiste). Existe porque o
# homing_override de fabrica termina com BED_MESH_PROFILE LOAD="default" e o
# BED_MESH_PROFILE SAVE=default e recusado pelo Klipper (nome reservado): sem isso
# um G28 no meio do print (pausa) trocava o mesh escalado pelo cru. Grava mesmo com
# FACTOR=1 e sem TRIM (mesh carregado de outro perfil vira o "default").

from . import bed_mesh

TRIM_MIN, TRIM_MAX, TRIM_N = 75.0, 275.0, 5


def trim_at(table, x, y):
    """Interpolacao bilinear da grade TRIM_N x TRIM_N (table[linha_y][coluna_x])."""
    step = (TRIM_MAX - TRIM_MIN) / (TRIM_N - 1)

    def idx(v):
        f = min(max((v - TRIM_MIN) / step, 0.0), TRIM_N - 1.0)
        i = min(int(f), TRIM_N - 2)
        return i, f - i
    i, fx = idx(x)
    j, fy = idx(y)
    a = table[j][i] * (1 - fx) + table[j][i + 1] * fx
    b = table[j + 1][i] * (1 - fx) + table[j + 1][i + 1] * fx
    return a * (1 - fy) + b * fy


class K2MeshScale:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        self.gcode.register_command(
            'BED_MESH_SCALE', self.cmd_BED_MESH_SCALE,
            desc='Multiplica o mesh ativo por FACTOR (0.0 a 1.0)')

    def cmd_BED_MESH_SCALE(self, gcmd):
        factor = gcmd.get_float('FACTOR', 1.0, minval=0.0, maxval=1.0)
        bedmesh = self.printer.lookup_object('bed_mesh')
        z_mesh = bedmesh.z_mesh
        if z_mesh is None or z_mesh.probed_matrix is None:
            gcmd.respond_info('BED_MESH_SCALE: sem mesh ativo, nada a escalar')
            return
        trim = gcmd.get('TRIM', '').strip()
        save = gcmd.get('SAVE', '').strip()
        table = None
        if trim:
            try:
                vals = [float(v) for v in trim.split(',')]
            except ValueError:
                raise gcmd.error('BED_MESH_SCALE: TRIM invalido')
            if len(vals) != TRIM_N * TRIM_N or max(map(abs, vals)) > 0.3:
                raise gcmd.error('BED_MESH_SCALE: TRIM precisa de %d valores (|v| <= 0.3)'
                                 % (TRIM_N * TRIM_N))
            table = [vals[r * TRIM_N:(r + 1) * TRIM_N] for r in range(TRIM_N)]
        if factor == 1.0 and table is None:
            if save:
                bedmesh.pmgr.save_profile(save)
            return
        matrix = [[z * factor for z in row] for row in z_mesh.probed_matrix]
        if table is not None:
            mp = z_mesh.get_mesh_params()
            xs = mp['min_x'], mp['max_x']
            ys = mp['min_y'], mp['max_y']
            for j, row in enumerate(matrix):
                y = ys[0] + (ys[1] - ys[0]) * j / max(len(matrix) - 1, 1)
                for i in range(len(row)):
                    x = xs[0] + (xs[1] - xs[0]) * i / max(len(row) - 1, 1)
                    row[i] += trim_at(table, x, y)
        new_mesh = bed_mesh.ZMesh(dict(z_mesh.get_mesh_params()), self.printer)
        try:
            new_mesh.build_mesh(matrix)
        except bed_mesh.BedMeshError as e:
            raise gcmd.error(str(e))
        # a compensacao termica do bico (blob prtouch) e um callback preso ao mesh:
        # sem copiar, reconstruir o mesh desligava os 0,05 mm a 220C
        ck = getattr(z_mesh, 'z_temp_compensation_callbak', None)
        if ck is not None:
            new_mesh.set_z_temp_compensation_callbak(ck)
        bedmesh.set_mesh(new_mesh)
        lo, hi = new_mesh.get_z_range()
        gcmd.respond_info(
            'BED_MESH_SCALE: mesh x%.3f%s aplicado (faixa %.3f a %.3f mm)'
            % (factor, ' + trim' if table else '', lo, hi))
        if save:
            bedmesh.pmgr.save_profile(save)


def load_config(config):
    return K2MeshScale(config)
