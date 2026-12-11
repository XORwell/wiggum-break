"""Prime counting."""


def count_primes(n):
    """Number of primes below n."""
    if n < 3:
        return 0
    is_prime = [True] * n
    is_prime[0] = is_prime[1] = False
    for k in range(2, int(n ** 0.5) + 1):
        if is_prime[k]:
            for m in range(k * k, n, k):
                is_prime[m] = False
    return sum(1 for flag in is_prime if flag)
