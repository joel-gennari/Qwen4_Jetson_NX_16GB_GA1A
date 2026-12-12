"""Extend the private shadow13 builder, leaving its sources and build untouched."""
import hashlib
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'shadow13'


def original():
    for name,digest in [('patch.py','394a61e3e39d86576efbd165677d1766c14b01c26d0289e3408b7811b5d1986e'),
                        ('shadow.hpp','51fbd4e9546adc74a5bc3ac003bafe93385c182de68850f34a8b4c270ef831b8')]:
        if hashlib.sha256((BASE/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Check original shadow13 '+name)
    spec = importlib.util.spec_from_file_location('shadow_builder',BASE/'patch.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


base = original()
once, old_draft, old_sampler = base.once, base.draft, base.sampler


def draft(source):
    s = once(old_draft(source),'#include "shadow.hpp"','#include "prefix.hpp"')
    s = once(s,'shadow13::pending = {};','prefix15::pending = {};')
    s = once(s,'                if (shadow_eligible) shadow13::pending.append(row,scores,top_k);\n','')
    anchor = '            int32_t predecessor = 0;'
    b = s.index('struct common_speculative_impl_draft_dflash2 final')
    e = s.index('// LiliCorr:',b)
    return s[:b]+once(s[b:e],anchor,'''            if (shadow_eligible && params.p_min == 0) {
                prefix15::observe_lattice(lattice + (size_t)(beg+1)*n_embd_dec, n_embd_dec, selector_top_k);
            }
'''+anchor)+s[e:]


def sampler(source):
    s = once(old_sampler(source),'#include "shadow.hpp"','#include "prefix.hpp"')
    s = once(s,'shadow13::counts shadow;', 'prefix15::counts shadow;')
    s = once(s,'draft.size() > size_t(shadow13::pending.width)',
             'draft.size() != size_t(prefix15::pending.width_seen)')
    return once(s,'''shadow.observe(shadow13::pending.rows[i], gsmpl->prev, opts.penalty_last_n,
                           opts.penalty_present, draft[i], id);''','shadow.observe(int(i), draft[i], id);')


if __name__ == '__main__':
    if sys.argv[1:] == ['--preflight']:
        sys.exit(0)
    base.HERE, base.draft, base.sampler = HERE, draft, sampler
    base.build()
