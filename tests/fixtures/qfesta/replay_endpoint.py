"""Replay the two endpoint samples with the published revision 10 sampler.

Use SageMath 10.1 and the pinned public bounded_sampler.py. See README.md.
This compares synthetic trial outcomes, with no claim of identical laws.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from math import isqrt
from pathlib import Path
import sys

import rate_check as check
from replay_rate import polynomial


def replay(source, challenge, response):
    check.check_inputs()
    here = Path(__file__).resolve().parent
    pins = json.loads((here/"inputs.json").read_bytes())
    path = source / "bounded_sampler.py"
    digest = sha256(path.read_bytes()).hexdigest()
    assert digest == pins["published_files"][path.name]
    assert digest == "caed833a8a9e03af73271559ca6619ce573c6fcd97c0abd6ccd1c05eb6e3c0e4"
    module = spec_from_file_location("r10_sampler", path)
    sampler = module_from_spec(module)
    module.loader.exec_module(sampler)
    assert sampler.TRIAL_CAP == 2**21 and sampler.DRAW_CAP == 256

    sys.path.insert(0, str(check.SETUP))
    from check_lower_bounds import guaranteed, PRIMES
    assert list(sampler.SMALL_PRIMES) == PRIMES
    coins = check.read(challenge)
    draws = list(check.sequence(coins))
    answers = check.read(response)
    cases = list(check.parameters())
    check.verify(cases, draws, answers, guaranteed)
    at = polynomial(coins)
    n = 1 << 390
    d = (1 << 130) - 3**81
    large = (1 << 260) + (1 << 130)*3**81 + 3**162
    output = dict(revision=pins["published_revision"], sampler_sha256=digest,
                  challenge_sha256=sha256(challenge.read_bytes()).hexdigest(),
                  response_sha256=sha256(response.read_bytes()).hexdigest(), cases=[])
    for case, (scale, degree, indices) in zip(cases[-2:], answers[-2:]):
        assert scale == 128
        r = d if degree == "d" else large
        norm = r*(n-r)
        _, _, p, target, height, radius = case
        assert p == 165*n-1 and target == 4*norm and p < norm
        counts = [0,0,0]
        for i in indices:
            u = at(i)
            assert u == draws[i]
            z, w, parity = check.decode(u, height, radius)
            t = isqrt(height-z*z)
            successes = 0
            v = target - p*(z*z+w*w)
            assert not parity or v % 2 == 0
            for swap in [0,1]:
                tape = [((2*radius).bit_length(), z+radius)]
                if t:
                    tape.append(((2*t).bit_length(),w+t))
                tape.extend([(3,swap)] + [(3,0)]*100)
                choices = iter(tape)

                def bits(width):
                    expected, x = next(choices)
                    assert width == expected and 0 <= x < 1 << width
                    return x

                try:
                    a, b, c, e = map(int,sampler.represent(norm, p, bits, trial_cap=1))
                except sampler.SamplingAbort as exc:
                    assert str(exc) == "quaternion trial cap"
                    continue
                successes += 1
                assert (c,e) == (z,w)
                assert (2*a+w)**2 + (2*b+z)**2 == v
            counts[successes] += 1
            assert successes == 2-(v&1), (degree,i,successes)
        output["cases"].append(dict(scale=scale, degree=degree, hits=len(indices),
                                    accepted=sum(j*c for j,c in enumerate(counts)),
                                    calls=2*len(indices), by_number_of_swaps=counts))
    return output


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Use sage -python replay_endpoint.py R10_DIR COINS_JSON HITS_JSON")
    print(json.dumps(replay(*map(Path,sys.argv[1:])), indent=2, sort_keys=True))
