#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mantem o EmulationStation "acordado" enquanto o Criptos esta aberto.

Cria um dispositivo virtual em /dev/uinput e envia KEY_UNKNOWN (240) a cada
N segundos. Esse codigo NAO esta no mapa do entrada.py, entao o Criptos
ignora o evento; o ES ve atividade e nao chega ao screensaver de video.

Uso: python3 keepalive.py [segundos]     (padrao: 30)

Se o kernel nao tiver /dev/uinput, o programa apenas encerra - o Criptos
continua funcionando normalmente.
"""

import fcntl
import os
import struct
import sys
import time

EV_KEY = 1
KEY_UNKNOWN = 240

# ioctls do uinput (UINPUT_IOCTL_BASE = 'U')
UI_SET_EVBIT = 0x40045564       # _IOW('U', 100, int)
UI_SET_KEYBIT = 0x40045565      # _IOW('U', 101, int)
UI_DEV_CREATE = 0x5501          # _IO('U', 1)
UI_DEV_DESTROY = 0x5502         # _IO('U', 2)


def evento(code, val, quando):
    t = int(quando)
    return struct.pack('QQHHi', t, 0, EV_KEY, code, val)


def main():
    periodo = 30
    if len(sys.argv) > 1:
        try:
            periodo = max(5, int(sys.argv[1]))
        except ValueError:
            pass

    try:
        fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK)
    except OSError:
        return 1                          # sem uinput: sem keepalive, sem dano

    try:
        fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
        fcntl.ioctl(fd, UI_SET_KEYBIT, KEY_UNKNOWN)

        # Forma antiga (struct uinput_user_dev, 1116 bytes): compativel com
        # o kernel 4.4 do R36S, que ainda nao tem UI_DEV_SETUP.
        cab = struct.pack('<80sHHHHI', b'CriptosKeepAlive',
                          3, 0x1234, 0x5678, 1, 0)
        zeros = struct.pack('<256i', *([0] * 256))
        os.write(fd, cab + zeros)
        fcntl.ioctl(fd, UI_DEV_CREATE)

        while True:
            agora = time.time()
            os.write(fd, evento(KEY_UNKNOWN, 1, agora) +
                          evento(KEY_UNKNOWN, 0, agora))
            time.sleep(periodo)
    except Exception:
        return 1
    finally:
        try:
            fcntl.ioctl(fd, UI_DEV_DESTROY)
        except Exception:
            pass
        try:
            os.close(fd)
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
