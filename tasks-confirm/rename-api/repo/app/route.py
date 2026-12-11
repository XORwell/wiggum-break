from units import conv


def route_length_km(legs_m):
    return sum(conv(x, 'm', 'km') for x in legs_m)
