"""Run the installed course Pegasus deck without disabling design rules."""
import pathlib
import subprocess
import sys

COURSE = pathlib.Path('/home/xl2345/ece4530')
REPO = COURSE / 'delta-sigma-adc'
cell = sys.argv[1]
run = REPO / 'layout_work' / 'verification' / cell
run.mkdir(parents=True, exist_ok=True)
gds = run / (cell + '.gds')

def execute(argv, cwd, logfile):
    with open(str(logfile), 'w') as output:
        result = subprocess.run(argv, cwd=str(cwd), stdout=output, stderr=subprocess.STDOUT)
    return result.returncode

status = execute(['strmout', '-library', 'adc', '-topCell', cell, '-view', 'layout',
                  '-strmFile', str(gds), '-layerMap', '/opt/cadence-designkits/gpdk045_v_6_0/gpdk045/gpdk045.layermap',
                  '-logFile', str(run / 'stream.log'), '-convertPin', 'geometryAndText'],
                 COURSE, run / 'stream.stdout')
stream_log = (run / 'stream.log').read_text()
unmapped = [line for line in stream_log.splitlines()
            if 'XSTRM-35' in line and "'instance:drawing'" not in line]
if status or unmapped or 'XSTRM-25' in stream_log or 'XSTRM-399' in stream_log:
    (run / 'status.txt').write_text('STREAM INPUT INVALID (process exit %d)\n' % status)
    sys.exit(status or 1)
control = run / 'drc.ctl'
control.write_text('''text_depth -primary;
virtual_connect -colon no;
virtual_connect -semicolon_as_colon yes;
virtual_connect -noname;
virtual_connect -report no;
virtual_connect -depth -primary;
report_summary -drc "%s.sum" -replace;
max_results -drc 1000;
results_db -drc "%s.drc_errors.ascii" -ascii;
abort_on_layout_error yes;
layout_format gdsii;
layout_path "%s";
''' % (cell, cell, gds))
technology = run / 'technology.rul'
technology.write_text('technology "gpdk045_pvs" -ruleSet "default" -techLib "/opt/cadence-designkits/gpdk045_v_6_0/pvtech.lib";\n')
status = execute(['/opt/cadence/PEGASUS232/bin/pegasus', '--log_dir', 'LOGS',
                  '-top_cell', cell, '--control', str(control), str(technology)],
                 run, run / 'drc.stdout')
(run / 'status.txt').write_text('DRC PROCESS EXIT: %d\n' % status)
if status:
    sys.exit(status)
summary = (run / (cell + '.sum')).read_text()
if 'Total Original Geometry           : 0 ' in summary:
    raise RuntimeError('Empty DRC input is not a valid verification result')
source = REPO / 'layout_work/reference.cdl'
if source.exists() and ('.SUBCKT ' + cell + ' ') in source.read_text():
    lvs = run / 'lvs'
    lvs.mkdir(exist_ok=True)
    ctl = lvs / 'lvs.ctl'
    ctl.write_text('''text_depth -primary;
virtual_connect -colon no;
virtual_connect -semicolon_as_colon yes;
virtual_connect -noname;
virtual_connect -report no;
virtual_connect -depth -primary;
lvs_ignore_ports no;
lvs_expand_cell_on_error no;
lvs_break_ambig_max 32;
lvs_abort -softchk no;
lvs_abort -supply_error no;
lvs_find_shorts no;
lvs_report_file "%s.rep";
lvs_report_max 50 -mismatched_net_limit 100;
lvs_run_erc_checks yes;
lvs_report_opt -none;
report_summary -erc "%s.erc.sum" -replace;
max_results -erc 1000;
results_db -erc "%s.erc_errors.ascii" -ascii;
schematic_format cdl;
schematic_path "%s";
abort_on_layout_error yes;
layout_format gdsii;
layout_path "%s";
''' % (cell, cell, cell, source, gds))
    status = execute(['/opt/cadence/PEGASUS232/bin/pegasus', '-lvs', '-top_cell', cell,
                      '-source_top_cell', cell, '-log_dir', 'LOGS', '-spice', str(lvs / 'extracted.spi'),
                      '-control', str(ctl), str(technology)], lvs, lvs / 'lvs.stdout')
    with open(str(run / 'status.txt'), 'a') as output:
        output.write('LVS PROCESS EXIT: %d\n' % status)
