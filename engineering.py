"""Checks for explicit, source-backed quantities and axis-aligned obstructions.

Runs on numeric inputs only. No eval(), dynamic imports or user file access.
"""
from math import fsum, isfinite, sqrt

# Dimension and multiplier to canonical SI or to a dimension-specific basis.
UNITS = {}
for dim, factors in {
    "ratio": {"1": 1, "%": .01, "ppm": 1e-6},
    "length": {"mm": .001, "cm": .01, "m": 1, "km": 1000, "in": .0254, "ft": .3048, "yd": .9144},
    "area": {"mm2": 1e-6, "cm2": 1e-4, "m2": 1, "ft2": .3048**2, "in2": .0254**2, "acre": 4046.8564224},
    "volume": {"m3": 1, "L": .001, "ft3": .3048**3, "USgal": .003785411784},
    "flow": {"m3/s": 1, "L/s": .001, "L/min": 1/60000, "m3/h": 1/3600, "cfm": .3048**3/60,
             "cfs": .3048**3, "USgpm": .003785411784/60},
    "force": {"N": 1, "kN": 1000, "MN": 1e6, "lbf": 4.4482216152605, "kip": 4448.2216152605},
    "line load": {"N/m": 1, "kN/m": 1000, "lbf/ft": 4.4482216152605/.3048, "kip/ft": 4448.2216152605/.3048},
    "moment": {"N*m": 1, "kN*m": 1000, "lbf*ft": 4.4482216152605*.3048, "kip*ft": 4448.2216152605*.3048},
    "pressure": {"Pa": 1, "kPa": 1000, "MPa": 1e6, "GPa": 1e9, "bar": 1e5,
                 "psi": 4.4482216152605/.0254**2, "ksi": 4448.2216152605/.0254**2,
                 "psf": 4.4482216152605/.3048**2, "ksf": 4448.2216152605/.3048**2},
    "power": {"W": 1, "kW": 1000, "MW": 1e6, "BtuIT/h": 1055.05585262/3600, "TR": 12000*1055.05585262/3600},
    "apparent power": {"VA": 1, "kVA": 1000, "MVA": 1e6},
    "energy": {"J": 1, "kJ": 1000, "MJ": 1e6, "Wh": 3600, "kWh": 3.6e6, "MWh": 3.6e9},
    "voltage": {"V": 1, "kV": 1000, "mV": .001},
    "current": {"A": 1, "kA": 1000, "mA": .001},
    "temperature interval": {"deltaK": 1, "deltaC": 1, "deltaF": 5/9},
}.items():
    for sym, factor in factors.items():
        UNITS[sym] = dim, factor


def finite(x):
    if isinstance(x, bool) or not isinstance(x, (float, int)) or not isfinite(x):
        raise ValueError("finite numbers only")
    return float(x)


def margin(value, unit, relation, limit, limit_unit, uncertainty=0):
    """Compare the most adverse endpoint of an absolute uncertainty interval."""
    if unit not in UNITS or limit_unit not in UNITS:
        raise ValueError("unrecognized unit; convert explicitly using a documented basis")
    dim, scale = UNITS[unit]
    target, base = UNITS[limit_unit]
    if dim != target:
        raise ValueError(f"dimension mismatch: {dim} versus {target}")
    x, u, y = map(finite, (value, uncertainty, limit))
    if u < 0 or relation not in ("<=", ">=", "<", ">"):
        raise ValueError("expected nonnegative absolute uncertainty and a one-sided inequality")
    sign = 1 if relation[0] == "<" else -1
    worst = finite((x + sign*u) * scale / base)
    spare = finite(sign * (y - worst))
    # Do not certify an exactly binding strict inequality due to roundoff.
    fuzz = max(abs(y), abs(worst))*1e-13
    if abs(spare) <= fuzz:
        spare = 0.0
    return dict(worst=worst, limit=y, unit=limit_unit, margin=spare,
                passed=spare > 0 if len(relation) == 1 else spare >= 0)


def point(v):
    if len(v) != 3:
        raise ValueError("expected xyz")
    return tuple(map(finite, v))


def distance(a, b, lo, hi):
    """Exact segment/AABB minimization up to floating point rounding.

    Split at the six planes. On each interval, squared distance is quadratic.
    Evaluate the clamped stationary point and the ends, including point segments.
    """
    a, b, lo, hi = map(point, (a, b, lo, hi))
    if any(l > h for l, h in zip(lo, hi)):
        raise ValueError("reversed box")
    v = [y-x for x, y in zip(a, b)]
    ts = {0., 1.}
    for x, dx, l, h in zip(a, v, lo, hi):
        if dx:
            for edge in (l, h):
                t = (edge-x)/dx
                if 0 < t < 1:
                    ts.add(t)
    candidates = set(ts)
    knots = sorted(ts)
    for start, stop in zip(knots, knots[1:]):
        t = (start+stop)*.5
        terms = []
        for x, dx, l, h in zip(a, v, lo, hi):
            y = x+dx*t
            if y < l or y > h:
                terms.append((dx, x - (l if y < l else h)))
        den = fsum(d*d for d, _ in terms)
        if den > 0:
            t0 = -fsum(d*x for d, x in terms)/den
            candidates.add(min(stop, max(start, t0)))
    def at(t):
        p = [x+dx*t for x, dx in zip(a, v)]
        d2 = fsum(max(l-y, 0., y-h)**2 for y, l, h in zip(p, lo, hi))
        return sqrt(d2), t, p
    return min(at(t) for t in candidates)


def clearance(points, boxes, radius, gap):
    """Treat the run as a union of capsules, including end caps and joints."""
    pts = [point(p) for p in points]
    r, g = map(finite, (radius, gap))
    if r < 0 or g < 0 or len(pts)<2 or not boxes or (len(pts)-1)*len(boxes) > 50000:
        raise ValueError("need a path, 1+ boxes, nonnegative sizes, <=50000 pairs")
    rows = []
    for k, box in enumerate(boxes):
        d, i, t, xyz = min((d, i, t, xyz) for i, (a,b) in enumerate(zip(pts, pts[1:]))
                           for d,t,xyz in [distance(a, b, box["lo"], box["hi"])])
        slack = d - (r+g)
        if abs(slack) <= 1e-12*max(d, r+g):
            slack = 0.
        rows.append(dict(box=str(box.get("id", k)), segment=i, t=t, xyz=xyz,
                         slack=slack, passed=slack >= 0 and d > 0))
    return dict(checked=len(rows), violations=sum(not a["passed"] for a in rows),
                tightest=sorted(rows, key=lambda a:a["slack"])[:12],
                geometry="Euclidean centerline to AABB minus radius and required gap. "
                         "Contact at zero radius counts as intersection. No bend-radius or topology test.")


def separation(first, second, minimum, axis="y", tolerance=0):
    """Largest clear axis for every pair of full 3D boxes from two systems.

    Intersect the connected safe ranges around zero under a rigid translation
    of the first group. No discretization of translation. Touching at the
    prescribed positive minimum is allowed.
    """
    if axis not in ("x", "y", "z", "xy", "xz", "yz", "xyz"):
        raise ValueError("axis must be x, y, z, xy, xz, yz or xyz")
    axes = {"xyz".index(k) for k in axis}
    q=next(iter(axes)) if len(axes)==1 else None
    g,u=finite(minimum),finite(tolerance)
    if g<=0 or u<0 or not first or not second or len(first)*len(second)>60000:
        raise ValueError("positive target, nonnegative tolerance, 1..60000 pairs")
    finite(2*u)
    def prepare(group):
        out=[]
        for i,box in enumerate(group):
            lo,hi=point(box["lo"]),point(box["hi"])
            if any(a>b for a,b in zip(lo,hi)):
                raise ValueError("reversed box")
            out.append((lo,hi,str(box.get("id",i))))
        return out
    A,B=prepare(first),prepare(second)
    lower=upper=None
    worst=None
    failures=0
    joint_worst = None
    limiting = None
    vulnerable = 0
    for alo,ahi,aname in A:
        for blo,bhi,bname in B:
            gaps=[max(0.,alo[k]-bhi[k],blo[k]-ahi[k]) for k in range(3)]
            measure=max(gaps)
            failures+=int(measure<g)
            pair=[aname,bname]
            if worst is None or measure<worst["gap"]:
                worst=dict(gap=measure,pair=pair,slack=measure-g,axis_gaps=gaps)
            if q is None:
                # Each axis can close by 2u, independently. The worst
                # displacement for one pair need not govern another pair.
                # A single pair suffices to disprove clearance of the group.
                delta=[]
                after=[]
                for k,d in enumerate(gaps):
                    change=min(d,2*u) if k in axes else 0.
                    delta.append(change if ahi[k]<=blo[k] else -change)
                    after.append(d-change)
                critical=max(after)
                vulnerable+=int(critical<g)
                if joint_worst is None or critical<joint_worst["gap"]:
                    joint_worst=dict(gap=critical,slack=critical-g,pair=pair,
                                     first_shift=[x/2 for x in delta],
                                     second_shift=[-x/2 for x in delta])
                if all(gaps[k]<g for k in range(3) if k not in axes):
                    bound=(max(gaps[k] for k in axes)-g)/2
                    if limiting is None or bound<limiting["value"]:
                        limiting=dict(value=bound,pair=pair)
                continue
            if any(gaps[k]>=g for k in range(3) if k!=q):
                continue
            # Pair fails iff translation is inside this open forbidden interval.
            a,b=blo[q]-ahi[q]-g, bhi[q]-alo[q]+g
            if a>=0 and (upper is None or a<upper["value"]):
                upper=dict(value=a,pair=pair)
            if b<=0 and (lower is None or b>lower["value"]):
                lower=dict(value=b,pair=pair)
    out=dict(checked=len(A)*len(B),violations=failures,tightest=worst,axis=axis,
             basis="Largest clear axis between full AABBs. Rigid first-group translation relative to second; other obstacles and endpoints excluded.")
    if q is None:
        out.update(robust_to_independent_plus_minus=u,robust_pass=(vulnerable==0),
                   vulnerable_pairs=vulnerable, worst_case=joint_worst,
                   limit_status="infeasible at nominal" if failures else
                                "bounded" if limiting is not None else "unbounded on selected axes",
                   max_per_axis_per_system=None if failures else limiting)
        out["basis"] += (" Each system can move independently within ±tolerance on every selected "
                         "axis. The witness concerns one pair. Counts are not simultaneous violations.")
        return out
    if not failures:
        out["negative_limit"]=lower
        out["positive_limit"]=upper
        out["robust_to_independent_plus_minus"]=u
        out["robust_pass"]=bool((not lower or lower["value"]<=-2*u) and (not upper or upper["value"]>=2*u))
    return out


def reconcile(rows, reported, digits=0, line_tolerance=0):
    """Reconcile independently supplied amounts at issue precision, rounding only the sum.

    Deliberately accepts decimal strings. A line tolerance is inclusive.
    Each required item must appear once. The caller verifies population completeness.
    """
    from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

    def money(x):
        try:
            if isinstance(x, bool) or not isinstance(x, (float, int, str)) or len(str(x)) > 60:
                raise ValueError()
            d = Decimal(str(x))
            if not d.is_finite() or d.as_tuple().exponent < -30 or d.adjusted() > 20 or d.as_tuple().exponent > 20:
                raise ValueError()
            return d
        except (InvalidOperation, ValueError):
            raise ValueError("expected finite plain decimal amounts in one unit") from None

    if type(digits) is not int or not 0 <= digits <= 9 or not isinstance(rows, list) or not 1 <= len(rows) <= 5000:
        raise ValueError("provide 1..5000 rows and digits 0..9")
    with localcontext() as ctx:
        ctx.prec = 70
        tol = money(line_tolerance)
        if tol < 0:
            raise ValueError("nonnegative tolerance required")
        quantum = Decimal(1).scaleb(-digits)
        def rounded(n):
            return n.quantize(quantum, rounding=ROUND_HALF_UP)
        total = recomputed = rounded_each = Decimal(0)
        ids, errors, mismatches = set(), [], []
        largest = Decimal(0)
        for row in rows:
            key = row["id"].strip()
            if not key or key in ids:
                raise ValueError("duplicate or empty item ID")
            ids.add(key)
            saved, actual = money(row["saved"]), money(row["recomputed"])
            total += saved
            recomputed += actual
            rounded_each += rounded(actual)
            diff = abs(saved-actual)
            largest = max(largest, diff)
            if diff > tol:
                errors.append(key)
            if rounded(saved) != rounded(actual):
                mismatches.append(key)
        target = money(reported)
        report_ok = rounded(recomputed) == rounded(total) == target
        return dict(checked=len(ids), largest_absolute_difference=str(largest),
                    over_tolerance=len(errors), sample=errors[:12],
                    rounded_line_disagreements=len(mismatches), examples=mismatches[:12],
                    saved_sum=str(total), recomputed_sum=str(recomputed),
                    sum_then_round=str(rounded(recomputed)), round_then_sum=str(rounded_each),
                    reported=str(target), summary_agrees=report_ok, passed=report_ok and not errors,
                    basis="Sum before rounding, half away from zero. Inspect line rounding separately. "
                          "Input completeness and the formula basis require independent verification.")
