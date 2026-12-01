import psutil
import socket
import time


class NetworkMonitor:

    def __init__(self):
        self.previous_io = psutil.net_io_counters()
        self.previous_time = time.monotonic()

    def get_interfaces(self):
        interfaces = []

        addresses = psutil.net_if_addrs()
        stats = psutil.net_if_stats()

        for name, address_list in addresses.items():

            interface = {
                "name": name,
                "ipv4": [],
                "ipv6": [],
                "mac": None,
                "is_up": False,
                "speed": None,
                "mtu": None
            }

            for address in address_list:

                if address.family == socket.AF_INET:
                    interface["ipv4"].append(address.address)

                elif address.family == socket.AF_INET6:
                    interface["ipv6"].append(address.address)

                elif address.family == psutil.AF_LINK:
                    interface["mac"] = address.address

            if name in stats:
                interface["is_up"] = stats[name].isup
                interface["speed"] = stats[name].speed
                interface["mtu"] = stats[name].mtu

            interfaces.append(interface)

        return interfaces

    def get_network_speed(self):
        current_io = psutil.net_io_counters()
        current_time = time.monotonic()

        elapsed_time = current_time - self.previous_time

        upload_speed = None
        download_speed = None

        if current_io is None:
            return {
                "upload_speed": None,
                "download_speed": None,
                "total_sent": None,
                "total_received": None,
                "packets_sent": None,
                "packets_received": None
            }

        if self.previous_io is not None and elapsed_time > 0:

            upload_speed = max(
                0,
                current_io.bytes_sent -
                self.previous_io.bytes_sent
            ) / elapsed_time

            download_speed = max(
                0,
                current_io.bytes_recv -
                self.previous_io.bytes_recv
            ) / elapsed_time

        self.previous_io = current_io
        self.previous_time = current_time

        return {
            "upload_speed": upload_speed,
            "download_speed": download_speed,
            "total_sent": current_io.bytes_sent,
            "total_received": current_io.bytes_recv,
            "packets_sent": current_io.packets_sent,
            "packets_received": current_io.packets_recv
        }

    def get_network_info(self):
        return {
            "interfaces": self.get_interfaces(),
            "io": self.get_network_speed()
        }
