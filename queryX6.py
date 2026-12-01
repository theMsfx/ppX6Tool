import asyncio
from bleak import BleakClient, BleakScanner

ADDR = "39:88:8E:20:E9:84"
W, N = "0000ae01-0000-1000-8000-00805f9b34fb", "0000ae02-0000-1000-8000-00805f9b34fb"

def crc8(d):
    c = 0
    for b in d:
        c ^= b
        for _ in range(8):
            c = ((c << 1) ^ 0x07) & 0xFF if c & 0x80 else (c << 1) & 0xFF
    return c

def pkt(cmd, data=b"\x00"):
    return bytes([0x51, 0x78, cmd, 0x00, len(data) & 0xFF, len(data) >> 8]) + data + bytes([crc8(data), 0xFF])

async def main():
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=10)
    async with BleakClient(dev) as c:
        await c.start_notify(N, lambda _, d: print("  <-", d.hex(" ")))
        for name, cmd, data in [("status A3", 0xA3, b"\x00"), ("version A8", 0xA8, b"\x00"), ("battery AB", 0xAB, b"\x00")]:
            p = pkt(cmd, data)
            print(name, "->", p.hex(" "))
            await c.write_gatt_char(W, p, response=False)
            await asyncio.sleep(1.5)

asyncio.run(main())
