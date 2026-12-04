import sys


def read_password(prompt='Keystore password: ') -> str:
    stream = sys.stdin
    if stream is None:
        return ''
    if stream.isatty():
        import getpass
        return getpass.getpass(prompt)
    return stream.readline().rstrip('\n')
