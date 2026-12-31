"""Compare declared QoS with explicit expected class mappings."""
from fabricwise.checks import combine, finding
from fabricwise.models.enums import ResultStatus as S


def qos(ctx):
    required = ctx.policy.workload.network.qos
    if required is None:
        return []
    fabrics = {f.id: f for f in ctx.snapshot.fabrics}
    profiles = {p.id: p for p in ctx.snapshot.qos_profiles}
    ids, invalid = ctx.selected["fabrics"], ctx.invalid["fabrics"]
    states, notes, resources = [], [], list(ids + invalid)
    if invalid:
        states.append(S.UNKNOWN)
    for i in ids:
        profile = profiles.get(fabrics[i].qos_profile_id)
        if profile is None:
            states.append(S.UNKNOWN)
            notes.append(f"{i}: no declared QoS profile")
            continue
        resources.append(profile.id)
        if required.roce_mode is not None:
            value = profile.roce_mode
            states.append(S.UNKNOWN if value is None else S.PASS if value == required.roce_mode else S.FAIL)
            notes.append(f"{i}: mode={value}, expected={required.roce_mode}")
        for expected in required.traffic_classes:
            target = set(expected.dscp_values)
            matches = [c for c in profile.traffic_classes if target & set(c.dscp_values)]
            resources.extend(c.id for c in matches)
            if not matches:
                states.append(S.UNKNOWN)
                notes.append(f"{i}: no declared class for {sorted(target)}")
                continue
            if len(matches) != 1 or set(matches[0].dscp_values) != target:
                states.append(S.FAIL)
                notes.append(f"{i}: overlapping or unequal DSCP mapping for {sorted(target)}")
                continue
            cls = matches[0]
            states.append(S.PASS)
            for field in ("pfc_enabled", "ecn_enabled"):
                wanted = getattr(expected, field)
                if wanted is None:
                    continue
                actual = getattr(cls, field)
                states.append(S.UNKNOWN if actual is None else S.PASS if actual == wanted else S.FAIL)
                notes.append(f"{i}/{cls.id}: {field}={actual}, expected={wanted}")
    return [finding(ctx, "FW-NET-004", "network.qos", combine(states),
                    "; ".join(notes) or "No applicable fabric/profile selected.",
                    resources=resources, limitations=["Declared QoS consistency only; no operational congestion-control proof."])]
