def multiplica(a, b):
    return a * b


def divide_inteiro(a, b):
    if b == 0:
        raise ValueError("Divisor não pode ser zero")
    return a // b
