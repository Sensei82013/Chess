"""ngs.py: run an ngspice netlist through the ngspice shared library (KiCad 9 ships one; no ngspice.exe needed).
   from ngs import run;  vecs = run(netlist_text)  ->  {vector: numpy array} for the last plot
   python ngs.py file.cir   prints ngspice's output.
   Library: KiCad 9's ngspice.dll by default; set NGSPICE_DLL to use another (e.g. libngspice.so / .dylib).
   '.include models.lib' in a netlist always means the models.lib next to this file, and out('x.png') is the
   path of an output file in plots/, so the scripts can be run from any folder."""
import ctypes, os, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
DLL = os.environ.get('NGSPICE_DLL', r'C:\Program Files\KiCad\9.0\bin\ngspice.dll')
if hasattr(os, 'add_dll_directory') and os.path.isdir(os.path.dirname(DLL)):
    os.add_dll_directory(os.path.dirname(DLL))
def out(name, folder='plots'):
    """Path of an output file (plots/ by default), folder created on first use."""
    d = os.path.join(HERE, folder); os.makedirs(d, exist_ok=True); return os.path.join(d, name)
_ng = ctypes.CDLL(DLL)
_out = []
P = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
_cb_print = P(lambda s, i, p: _out.append(s.decode(errors='replace')) or 0)
_cb_stat = P(lambda s, i, p: 0)
_cb_exit = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)(lambda *a: 0)
_cb_data = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)(lambda *a: 0)
_cb_init = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)(lambda *a: 0)
_cb_bg = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)(lambda *a: 0)
_ng.ngSpice_Init(_cb_print, _cb_stat, _cb_exit, _cb_data, _cb_init, _cb_bg, None)
_ng.ngSpice_Command.argtypes = [ctypes.c_char_p]
_ng.ngSpice_CurPlot.restype = ctypes.c_char_p
_ng.ngSpice_AllVecs.restype = ctypes.POINTER(ctypes.c_char_p)
_ng.ngSpice_AllVecs.argtypes = [ctypes.c_char_p]
class VI(ctypes.Structure):
    _fields_ = [('name', ctypes.c_char_p), ('type', ctypes.c_int), ('flags', ctypes.c_short),
                ('realdata', ctypes.POINTER(ctypes.c_double)), ('compdata', ctypes.c_void_p), ('length', ctypes.c_int)]
_ng.ngGet_Vec_Info.restype = ctypes.POINTER(VI)
_ng.ngGet_Vec_Info.argtypes = [ctypes.c_char_p]

def cmd(c):
    _ng.ngSpice_Command(c.encode())

def run(net, analysis_cmds=('run',), want=None):
    """Load netlist text (title line first, '.end' last, no .control), run, return vectors of the current plot."""
    del _out[:]
    net = net.replace('.include models.lib', '.include "%s"' % os.path.join(HERE, 'models.lib').replace('\\', '/'))
    f = tempfile.NamedTemporaryFile('w', suffix='.cir', delete=False); f.write(net); f.close()
    cmd('destroy all'); cmd('remcirc')
    cmd('source ' + f.name.replace('\\', '/'))
    for c in analysis_cmds:
        cmd(c)
    plot = _ng.ngSpice_CurPlot().decode()
    names = []
    pp = _ng.ngSpice_AllVecs(plot.encode()); i = 0
    while pp[i]:
        names.append(pp[i].decode()); i += 1
    res = {}
    for n in names:
        if want and n not in want and n != 'time' and n != 'frequency': continue
        v = _ng.ngGet_Vec_Info(('%s.%s' % (plot, n)).encode()).contents
        if v.realdata:
            res[n.lower()] = np.ctypeslib.as_array(v.realdata, shape=(v.length,)).copy()
        elif v.compdata:
            a = np.ctypeslib.as_array(ctypes.cast(v.compdata, ctypes.POINTER(ctypes.c_double)), shape=(2 * v.length,)).copy()
            res[n.lower()] = a[0::2] + 1j * a[1::2]
    os.unlink(f.name)
    return res

def log(): return ''.join(l + '\n' for l in _out)

if __name__ == '__main__':
    r = run(open(sys.argv[1]).read()); print(log()); print(list(r))
