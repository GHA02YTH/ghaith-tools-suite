"""Ed25519 signing/verification (pure Python, RFC 8032 reference maths).

Used for Ghaith Tools Suite's own licence keys:
- the seller signs licence payloads with a private seed (kept secret),
- the app verifies them with the embedded public key.
"""
import hashlib

_B = 256
_Q = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493


def _h(data):
    return hashlib.sha512(data).digest()


def _expmod(b, e, m):
    return pow(b, e, m)


def _inv(x):
    return pow(x, _Q - 2, _Q)


_D = (-121665 * _inv(121666)) % _Q
_I = _expmod(2, (_Q - 1) // 4, _Q)


def _xrecover(y):
    xx = (y * y - 1) * _inv(_D * y * y + 1)
    x = _expmod(xx, (_Q + 3) // 8, _Q)
    if (x * x - xx) % _Q != 0:
        x = (x * _I) % _Q
    if x % 2 != 0:
        x = _Q - x
    return x


_BY = (4 * _inv(5)) % _Q
_BX = _xrecover(_BY)
_BASE = (_BX, _BY)


def _edwards(p, q):
    x1, y1 = p
    x2, y2 = q
    denom = _inv(1 + _D * x1 * x2 * y1 * y2)
    x3 = (x1 * y2 + x2 * y1) * denom % _Q
    denom2 = _inv(1 - _D * x1 * x2 * y1 * y2)
    y3 = (y1 * y2 + x1 * x2) * denom2 % _Q
    return x3, y3


def _scalarmult(p, e):
    if e == 0:
        return 0, 1
    q = _scalarmult(p, e // 2)
    q = _edwards(q, q)
    if e & 1:
        q = _edwards(q, p)
    return q


def _encodeint(y):
    return y.to_bytes(_B // 8, "little")


def _encodepoint(p):
    x, y = p
    bits = [(y >> i) & 1 for i in range(_B - 1)] + [x & 1]
    return bytes(sum(bits[i * 8 + j] << j for j in range(8)) for i in range(_B // 8))


def _bit(data, i):
    return (data[i // 8] >> (i % 8)) & 1


def _decodeint(data):
    return int.from_bytes(data, "little")


def _decodepoint(data):
    y = sum(2 ** i * _bit(data, i) for i in range(_B - 1))
    x = _xrecover(y)
    if x & 1 != _bit(data, _B - 1):
        x = _Q - x
    return x, y


def _hint(data):
    digest = _h(data)
    return sum(2 ** i * _bit(digest, i) for i in range(2 * _B))


def _secret_expand(seed):
    digest = _h(seed)
    a = 2 ** (_B - 2) + sum(2 ** i * _bit(digest, i) for i in range(3, _B - 2))
    return a, digest


def public_key(seed):
    """seed: 32 random bytes (private). Returns 32-byte public key."""
    a, _ = _secret_expand(seed)
    return _encodepoint(_scalarmult(_BASE, a))


def sign(message, seed, pub):
    a, digest = _secret_expand(seed)
    r = _hint(digest[_B // 8:_B // 4] + message)
    point_r = _scalarmult(_BASE, r)
    s = (r + _hint(_encodepoint(point_r) + pub + message) * a) % _L
    return _encodepoint(point_r) + _encodeint(s)


def verify(signature, message, pub):
    if len(signature) != 64 or len(pub) != 32:
        return False
    try:
        point_r = _decodepoint(signature[:32])
        point_a = _decodepoint(pub)
        s = _decodeint(signature[32:])
    except Exception:
        return False
    if s >= _L:
        return False
    check = _scalarmult(_BASE, s)
    expected = _edwards(point_r, _scalarmult(point_a, _hint(signature[:32] + pub + message)))
    return check == expected
