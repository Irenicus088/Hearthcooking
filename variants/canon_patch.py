# Hearthcooking 2.0+ (0.8.0): the kitchen recognises ingredients and dishes by their English names ("flour", "bread"...).
# In a game in another language those names come from the game's own strings ("Harina", "Pan"), so this patch passes
# them through hc::Canon() (variants/HcCanon.h), which turns Spanish words into the English ones and leaves English names
# as plain lowercase. Texts are NOT changed here: they come from Translations\Hearthcooking_<LANGUAGE>.txt.
# Use: python variants/canon_patch.py <src/plugin folder>
import os, re, shutil, sys
D = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
errors = []

def rd(n):
    return open(os.path.join(D, n), encoding='utf-8').read().split('\n')

def wr(n, L):
    open(os.path.join(D, n), 'w', encoding='utf-8', newline='\n').write('\n'.join(L))

def sub(L, old, new, what, count=1):
    hits = [i for i, l in enumerate(L) if old in l]
    if len(hits) < count:
        errors.append('falta %s: %r' % (what, old))
        return L
    for i in hits:
        L[i] = L[i].replace(old, new)
    return L

if any('hc::Canon' in l for l in rd('Cook.cpp')):
    print('ya aplicado')
    sys.exit(0)

LOWER = re.compile(r'^(\s*)std::transform\((\w+)\.begin\(\), \2\.end\(\), \2\.begin\(\), \[\]\(unsigned char (\w+)\) \{ return static_cast<char>\(std::tolower\(\3\)\); \}\);\s*$')
# ---- Cook.cpp
L = rd('Cook.cpp')
n_low = 0
for i, l in enumerate(L):
    m = LOWER.match(l)
    if m and m.group(2) not in ('kp', 'a_s'):
        L[i] = '%s%s = hc::Canon(%s);' % (m.group(1), m.group(2), m.group(2))
        n_low += 1
n_cs = 0
def cs(m):
    global n_cs
    n_cs += 1
    return 'hc::Canon(%s.name).find("%s")' % (m.group(1), m.group(2).lower())
for i, l in enumerate(L):
    L[i] = re.sub(r'\b((?:a_)?[uo])\.name\.find\("(eek|Clam|clam|Milk|Wine|Mead|abbage|oney)"\)', cs, l)
    L[i] = L[i].replace('hc::Canon(u.name).find("clam") == std::string::npos && hc::Canon(u.name).find("clam") == std::string::npos',
                        'hc::Canon(u.name).find("clam") == std::string::npos')
    L[i] = re.sub(r'Lower\(((?:g_units\[i\]|u)\.name)\) == "bread"', r'hc::Canon(\1) == "bread"', L[i])
L = sub(L, '#include "../sim/Kitchen.h"', '#include "../sim/Kitchen.h"\n#include "HcCanon.h"', 'include Cook')
if n_low < 20 or n_cs < 5:
    errors.append('Cook.cpp: pocos cambios (nombres %d, mayusculas %d): el autor cambio el codigo' % (n_low, n_cs))
wr('Cook.cpp', L)
# ---- Recipes.cpp
L = rd('Recipes.cpp')
L = sub(L, 'return Lower(a_name) + " | " + words;', 'return hc::Canon(a_name) + " | " + words;', 'MatchKey')
L = sub(L, 'name = Lower(result->GetName());', 'name = hc::Canon(result->GetName());', 'Skip')
L = sub(L, 'skipped |= !w.empty() && name == w;', 'skipped |= !w.empty() && name == hc::Canon(w);', 'Skip w')
inc = [i for i, l in enumerate(L) if l.startswith('#include')][-1]
L.insert(inc + 1, '#include "HcCanon.h"')
wr('Recipes.cpp', L)
# ---- Ui.cpp: capitals of accented letters (UTF-8)
L = rd('Ui.cpp')
old = ['\tstd::string Upper(std::string a_s)', '\t{', '\t\tfor (auto& c : a_s) {',
       '\t\t\tc = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));', '\t\t}', '\t\treturn a_s;', '\t}']
new = ['\tstd::string Upper(std::string a_s)', '\t{',
       '\t\tfor (std::size_t i = 0; i < a_s.size(); ++i) {',
       '\t\t\tconst auto c = static_cast<unsigned char>(a_s[i]);',
       '\t\t\t// UTF-8 Latin-1 lowercase (U+00E0..U+00FE, not U+00F7): to their capitals',
       '\t\t\tif (c == 0xC3 && i + 1 < a_s.size()) {',
       '\t\t\t\tconst auto n = static_cast<unsigned char>(a_s[i + 1]);',
       '\t\t\t\tif (n >= 0xA0 && n <= 0xBE && n != 0xB7) {',
       '\t\t\t\t\ta_s[i + 1] = static_cast<char>(n - 0x20);',
       '\t\t\t\t}', '\t\t\t\t++i;', '\t\t\t\tcontinue;', '\t\t\t}',
       '\t\t\tif (c < 0x80) {', '\t\t\t\ta_s[i] = static_cast<char>(std::toupper(c));', '\t\t\t}',
       '\t\t}', '\t\treturn a_s;', '\t}']
for i in range(len(L)):
    if L[i:i + len(old)] == old:
        L[i:i + len(old)] = new
        break
else:
    errors.append('Ui.cpp: no encontre Upper()')
wr('Ui.cpp', L)
# ---- HUD messages written in the code without Tr() ("That was burnt.", 0.8.2's "couldn't draw the kitchen"):
# through the translation file like every other line (none of them is an error: older code may not have them)
n_hud = 0
HUDRX = re.compile(r'ShowHUDMessage\("((?:[^"\\]|\\.)*)"\)')
for fn in sorted(os.listdir(D)):
    if not fn.endswith('.cpp'):
        continue
    L = rd(fn)
    hit = False
    for i, l in enumerate(L):
        new, k = HUDRX.subn(r'ShowHUDMessage(Lang::Tr("\1").c_str())', l)
        if k:
            L[i] = new
            n_hud += k
            hit = True
    if hit:
        if not any(l.strip() == '#include "Lang.h"' for l in L):
            inc = [i for i, l in enumerate(L) if l.startswith('#include')][0]
            L.insert(inc + 1, '#include "Lang.h"')
        wr(fn, L)
shutil.copy(os.path.join(HERE, 'HcCanon.h'), os.path.join(D, 'HcCanon.h'))
if errors:
    print('ERRORES:')
    for e in errors:
        print('  ', e)
    sys.exit(1)
print('aplicado: nombres %d, mayusculas %d, avisos %d' % (n_low, n_cs, n_hud))
