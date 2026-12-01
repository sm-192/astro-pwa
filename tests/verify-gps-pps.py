"""PPS discovery/config fixtures. Never reads real GPIO or changes system time."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import importlib.util

spec = importlib.util.spec_from_file_location('ppsconfig', Path(__file__).resolve().parents[1]/'deploy/gps-pps-config.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with TemporaryDirectory() as root:
    root = Path(root);sysfs = root/'sys';dev = root/'dev'
    assert module.find_gpio_pps(sysfs, dev) is None
    pps = sysfs/'class/pps/pps0';pps.mkdir(parents=True);(pps/'name').write_text('ptp0\n')
    assert module.find_gpio_pps(sysfs, dev) is None
    platform = sysfs/'bus/platform/devices/pps@12';node = platform/'of_node';node.mkdir(parents=True)
    (node/'gpios').write_bytes(b'\0\0\0\x2e'+(18).to_bytes(4,'big')+b'\0\0\0\0')
    (node/'compatible').write_bytes(b'pps-gpio\0')
    # The final driver name is checked; fixture directories need no real driver.
    (platform/'driver').mkdir();(platform/'driver'/'unused').touch()
    with patch.object(Path,'resolve',lambda p:Path('/fixture/pps-gpio') if p.name=='driver' else p), patch.object(Path,'is_char_device',return_value=True):
        assert module.find_gpio_pps(sysfs, dev) is None  # PTP is never mistaken for PPS.
        source = sysfs/'class/pps/pps4';source.mkdir();(source/'name').write_text('pps@12.-1\n')
        assert module.find_gpio_pps(sysfs, dev)==dev/'pps4'  # No dependence on numbering.
        (node/'gpios').write_bytes(b'\0\0\0\x2e'+(17).to_bytes(4,'big')+b'\0\0\0\0')
        assert module.find_gpio_pps(sysfs, dev) is None
        (node/'gpios').write_bytes(b'\0\0\0\x2e'+(18).to_bytes(4,'big')+b'\0\0\0\0')
        duplicate = sysfs/'class/pps/pps5';duplicate.mkdir();(duplicate/'name').write_text('pps@12.-1\n')
        assert module.find_gpio_pps(sysfs, dev) is None  # Ambiguity falls back safely.
    directory = root/'run'
    module.write_config(directory, None);assert 'refclock PPS' not in (directory/'pps.conf').read_text()
    module.write_config(directory, Path('/dev/pps4'))
    text = (directory/'pps.conf').read_text();assert 'lock GPS' in text and 'prefer' in text and '/dev/pps4' in text
    module.write_config(directory, None);assert 'refclock PPS' not in (directory/'pps.conf').read_text()
print('PASS GPIO18 identification, PTP exclusion, device renumbering, missing/ambiguous PPS fallback, GPS-locked config')
