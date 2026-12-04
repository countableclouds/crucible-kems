"""Exact public parameters and codec tables for the candidate HQC progression.

No attack estimator, native execution, admission decision or resource collection.
The progression is project-defined; only its last point matches HQC v5.1 HQC-1.
"""
from functools import lru_cache
from math import isqrt

RELEASE = 'staged-v51-research-v4'
UPSTREAM = '06567ccbad10580d78dd7863b15d23f41076d57f'


def prime(n):
    return type(n) is int and n >= 2 and all(n % d for d in range(2, isqrt(n) + 1))


def primitive_prime(n):
    if not prime(n) or n == 2:
        return False
    remaining, divisors, p = n - 1, [], 2
    while p * p <= remaining:
        if remaining % p == 0:
            divisors.append(p)
            while remaining % p == 0:
                remaining //= p
        p += 1
    if remaining > 1:
        divisors.append(remaining)
    return all(pow(2, (n - 1) // p, n) != 1 for p in divisors)


@lru_cache(maxsize=67, typed=True)
def parameters(weight):
    if type(weight) is not int or not 1 <= weight <= 67:
        raise ValueError('HQC candidate weight must be an integer from 1 through 67')
    encryption = (76 * weight + 66) // 67
    dimension = (16 * weight + 66) // 67
    delta = (15 * weight + 66) // 67
    repetitions = 1 if weight <= 6 else 2 if weight <= 30 else 3
    code_length = 128 * repetitions * (dimension + 2 * delta)
    n = code_length + 1
    while not primitive_prime(n):
        n += 1
    # Return an immutable tuple internally; public callers get a fresh mapping.
    return (n, weight, encryption, encryption, dimension, delta,
            dimension + 2 * delta, repetitions, 128 * repetitions, code_length)


FIELDS = ('n', 'secret_weight', 'encryption_weight', 'error_weight', 'rs_dimension',
          'rs_delta', 'rs_length', 'rm_repetitions', 'rm_length', 'code_length')


def tuple_for(weight):
    return dict(zip(FIELDS, parameters(weight)))


def sizes(p):
    return {'public_key': 32 + (p['n'] + 7) // 8,
            'private_key': 32,
            'ciphertext': (p['n'] + 7) // 8 + p['code_length'] // 8 + 16,
            'shared_secret': 32}


def validate(p):
    if (not isinstance(p, dict) or set(p) != set(FIELDS) or
            any(type(v) is not int for v in p.values()) or
            p != tuple_for(p['secret_weight'])):
        raise ValueError('Parameters differ from the exact staged HQC progression')
    return p


def gf_multiply(a, b):
    result = 0
    for _ in range(8):
        if b & 1:
            result ^= a
        b >>= 1
        a = ((a << 1) ^ (0x11b if a & 128 else 0)) & 255
    return result


def alpha_power(exponent):
    result, base = 1, 3
    exponent %= 255
    while exponent:
        if exponent & 1:
            result = gf_multiply(result, base)
        base = gf_multiply(base, base)
        exponent >>= 1
    return result


def rs_generator(delta):
    if type(delta) is not int or not 1 <= delta <= 15:
        raise ValueError('Expected RS correction capacity from 1 through 15')
    result = [1]
    for j in range(1, 2 * delta + 1):
        root, following = alpha_power(j), [0] * (len(result) + 1)
        for i, value in enumerate(result):
            following[i] ^= gf_multiply(value, root)
            following[i + 1] ^= value
        result = following
    return tuple(result)
