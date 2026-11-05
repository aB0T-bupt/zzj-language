def is_prime(value: int) -> bool:
    if value < 2:
        return False
    divisor = 2
    while divisor * divisor <= value:
        if value % divisor == 0:
            return False
        divisor = divisor + 1
    return True


def main():
    limit = 1200
    current = 2
    count = 0
    checksum = 0
    while current <= limit:
        if is_prime(current):
            count = count + 1
            checksum = checksum + current
        current = current + 1
    print(f"{count}:{checksum}")


if __name__ == "__main__":
    main()
