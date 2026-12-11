from units import conv


def pace_min_per_mi(minutes, meters):
    return round(minutes / conv(meters, 'm', 'mi'), 2)
