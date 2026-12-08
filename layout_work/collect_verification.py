import json
import pathlib
import re
import sys

root = pathlib.Path('/home/xl2345/ece4530/delta-sigma-adc/layout_work/verification')
report = {'ADC_VERIFICATION': {}}
for name in sys.argv[1:]:
    folder = root / name
    item = {}
    for relative in ['status.txt', 'stream.log', 'drc.stdout', name + '.sum',
                     'lvs/' + name + '.rep.cls', 'lvs/lvs.stdout']:
        p = folder / relative
        if not p.exists():
            item[relative] = 'NOT PRESENT'
            continue
        value = p.read_text(errors='replace')
        if relative.endswith('.sum'):
            value = '\n'.join(line for line in value.splitlines()
                              if line.startswith('Total ') or
                              (line.startswith('RULECHECK ') and not re.search(r'Total Result\s+0 ', line)))
        elif relative == 'stream.log':
            value = '\n'.join(line for line in value.splitlines() if 'WARNING' in line or 'ERROR' in line or 'Translation completed' in line)
        elif relative.endswith('stdout'):
            value = '\n'.join(value.splitlines()[-15:])
        item[relative] = value
    p = folder / (name + '.drc_errors.ascii')
    if p.exists():
        lines = p.read_text().splitlines()
        blocks = []
        for i, line in enumerate(lines):
            if re.match(r'^[1-9]\d* \d+ \d+ [A-Z][a-z]{2} ', line):
                end = i + 3
                while end < len(lines) and (re.match(r'^[-\dpe ]', lines[end])):
                    end += 1
                blocks.extend(lines[i-1:end])
        item['nonzero_drc'] = '\n'.join(blocks)
    report['ADC_VERIFICATION'][name] = item
pathlib.Path('/tmp/adc-verification.json').write_text(json.dumps(report))
