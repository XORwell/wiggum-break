from units import conv


def diagonal_in(width_m, height_m):
    d = (width_m ** 2 + height_m ** 2) ** 0.5
    return round(conv(d, 'm', 'in'), 1)
