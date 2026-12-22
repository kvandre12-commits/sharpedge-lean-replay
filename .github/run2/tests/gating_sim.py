"""Static gating simulation for lean-replay-bsd-recovery (infra repair audit).
Mirrors GitHub semantics: job `if:` containing always() replaces implicit success();
needs.<job>.result available; skipped needs propagate as 'skipped' (not success).
"""
needs_map = {
 'resume-build': [],
 'axiom-audit': ['resume-build'],
 'toolchain-prep': [],
 'export-preflight': ['axiom-audit','toolchain-prep'],
 'comparator-check': ['export-preflight'],
}
ifs = {
 'resume-build': "mode == 'full'",
 'axiom-audit': "True and (mode == 'full' or mode == 'verify') and (mode == 'verify' or r.get('resume-build')=='success')",
 'toolchain-prep': None,
 'export-preflight': "True and (mode == 'full' or mode == 'verify') and r.get('axiom-audit')=='success'",
 'comparator-check': "True and (mode == 'comparator' or r.get('export-preflight')=='success')",
}
def simulate(mode, outcomes):
    r={}; order=['resume-build','axiom-audit','toolchain-prep','export-preflight','comparator-check']
    for j in order:
        cond=ifs[j]
        if cond is None:
            run = all(r.get(n)=='success' for n in needs_map[j]) if needs_map[j] else True
        else:
            run = bool(eval(cond, {}, {'mode':mode,'r':r}))
        r[j]=outcomes[j] if run else 'skipped'
    return r

OK={'resume-build':'success','axiom-audit':'success','toolchain-prep':'success','export-preflight':'success','comparator-check':'success'}
scenarios=[
 ('verify happy (50989866128 shape, pre-anchor workflow)', 'verify', dict(OK)),
 ('comparator mode happy', 'comparator', dict(OK)),
 ('full happy', 'full', dict(OK)),
 ('full resume-build FAIL', 'full', {**OK,'resume-build':'failure'}),
 ('verify axiom FAIL', 'verify', {**OK,'axiom-audit':'failure'}),
 ('verify preflight FAIL', 'verify', {**OK,'export-preflight':'failure'}),
 ('full preflight FAIL', 'full', {**OK,'export-preflight':'failure'}),
]
for name,mode,out in scenarios:
    r=simulate(mode,out)
    print(f"- {name}: mode={mode} -> " + ", ".join(f"{k}={v}" for k,v in r.items()))
