"""Time two artificial primitives, without reading or solving any acceptance problem."""

from statistics import median
from timeit import repeat

from geoenclosure import krawczyk
from geoenclosure.box import Box
from geoenclosure.enclose import from_box, point, precision, sq
from geoenclosure.read import Sign, sign


def main():
    with precision(128, backend="arb"):
        two, three = point(2), point(3)
        near = Box([("5/4", "3/2"), ("5/4", "3/2")])
        far = Box([(2, 3), (2, 3)])

        def F(z):
            x, y = z
            return sq(x) + y - three, sq(y) + x - three

        def jacobian(z):
            x, y = z
            return ((two*x, point(1)), (point(1), two*y))

        def cheap():
            return sign(F(from_box(far))[0])

        def full():
            return krawczyk.test(near, F, jacobian).status

        for label, operation, expected in (("sign", cheap, Sign.POS),
                                          ("Krawczyk", full, krawczyk.KStatus.UNIQUE_ROOT)):
            if operation() != expected:
                raise RuntimeError(label)
            times = repeat(operation, number=500, repeat=5)
            print(f"{label} median_us {median(times) * 1e6 / 500:.2f}")


if __name__ == "__main__":
    main()
