"""Compare native Fusion STEP exports with the CadQuery v3 reference geometry."""
import json
from pathlib import Path
import cadquery as cq

HERE = Path(__file__).resolve().parent


def main():
    results = {}
    native = {}
    for name in ('base', 'lid'):
        a = cq.importers.importStep(str(HERE / 'out' / (name + '.step'))).val()
        b = cq.importers.importStep(str(HERE / 'reference' / (name + '.step'))).val()
        native[name] = a
        difference = a.cut(b).Volume() + b.cut(a).Volume()
        bbox = a.BoundingBox()
        results[name] = {'valid': a.isValid(), 'solids': len(a.Solids()),
                         'volume_mm3': a.Volume(), 'reference_volume_mm3': b.Volume(),
                         'symmetric_difference_mm3': difference,
                         'bounds_mm': [bbox.xmin, bbox.ymin, bbox.zmin, bbox.xmax, bbox.ymax, bbox.zmax]}
        assert a.isValid() and len(a.Solids()) == 1
        assert difference < 0.001, (name, difference)
    base, lid = native['base'], native['lid']
    results['seated_intersection_mm3'] = base.intersect(lid).Volume()
    assert results['seated_intersection_mm3'] < 0.001
    results['lateral_fit_checks'] = []
    for distance in (-0.06, -0.045, 0.045, 0.06):
        for axis in (0, 1):
            delta = [0, 0, 0]
            delta[axis] = distance
            overlap = base.intersect(lid.translate(tuple(delta))).Volume()
            results['lateral_fit_checks'].append({'axis': 'XY'[axis], 'offset_mm': distance, 'overlap_mm3': overlap})
            if abs(distance) < 0.05:
                assert overlap < 0.001
            else:
                assert overlap > 0.001
    (HERE / 'out' / 'geometry-check.json').write_text(json.dumps(results, indent=2) + '\n')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
