"""Local modules can coexist. Only one registrar may assign global parents."""
def prepare(ev,raw,review,claims,pending):
    from . import wall_zones,casework_zones,assembly_scope,stacked_casework,wall_ensemble
    wall_zones.prepare(ev,raw,review,claims)
    casework_zones.prepare(ev,raw,claims,review['roles'])
    # The registrars below reconstruct the WHOLE owner graph for answers
    # without explicit roles. Rebuilding a typed graph here drops its keys
    # while leaving the original parent links behind.
    if any(c.get('typed') for c in claims.values()):
        return {}
    return unique_registration({
        'assembly':assembly_scope.prepare(ev,raw,review),
        'stack_candidates':stacked_casework.propose(raw,review),
        'wall_set':wall_ensemble.propose(ev,raw,review),
    },pending)

def unique_registration(candidates,pending):
    proposals={k:v for k,v in candidates.items() if v}
    if len(proposals)<=1:return proposals
    # All three registrars write the same global owner namespace. Preserve
    # local claims but withhold incompatible full-item reconstructions.
    pending.append(dict(kind='competing_registrations',candidates=sorted(proposals)))
    return {}
