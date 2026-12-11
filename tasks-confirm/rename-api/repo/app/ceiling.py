from units import conv


def ceiling_ft(height_m):
    return round(conv(height_m, 'm', 'ft'), 2)
