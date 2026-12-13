"""Local test channel only. No network discovery or pairing protocol."""
from dataclasses import dataclass
from secrets import token_bytes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag


@dataclass
class LocalChannel:
    binding: str
    key: bytes | None = None

    def rotate(self):
        self.key = AESGCM.generate_key(bit_length=256)

    def revoke(self):
        self.key = None

    def seal(self, data, sequence):
        if not self.key:
            raise PermissionError("unpaired")
        nonce = token_bytes(12)
        return nonce + AESGCM(self.key).encrypt(nonce, data, self.aad(sequence))

    def aad(self, sequence):
        return f"synthetic-v1/{self.binding}/{sequence}".encode()

    def open(self, packet, sequence):
        if not self.key or not 28 <= len(packet) <= 524288:
            raise PermissionError("invalid envelope")
        try:
            return AESGCM(self.key).decrypt(packet[:12], packet[12:], self.aad(sequence))
        except InvalidTag:
            raise PermissionError("invalid envelope") from None
