"""Long synthetic Python trace for the one-shot launcher. No execution or answer key."""
def prompt():
    def block(name):
        return ''.join(f'{name}_{i:05d} = {i%977:03d}\n' for i in range(1600))
    return ('Trace this Python module. Reply with only the decimal integer printed.\n'
            'def charge(n):\n    return 3 if n < 7 else 9\n'
            + block('quota') +
            'def invoice(n):\n    return n * charge(n) + 5\n'
            + block('offset') +
            'print(invoice(7))')


if __name__ == '__main__':
    print(prompt())
