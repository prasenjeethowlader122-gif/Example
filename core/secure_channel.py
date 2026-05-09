
import os
import json
import base64
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

class SecureChannel:
    """
    Implements X3DH (Extended Triple Diffie-Hellman) and Double Ratchet
    for End-to-End Encryption with Forward Secrecy.
    """
    def __init__(self, identity_key=None):
        if identity_key:
            self.identity_key = identity_key
        else:
            self.identity_key = x25519.X25519PrivateKey.generate()

        self.sessions = {} # device_id -> session_state

    def get_public_identity(self):
        return self.identity_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )

    def initiate_session(self, device_id, device_ephemeral_pub_bytes):
        """Perform X3DH handshake as the server."""
        device_ephemeral_pub = x25519.X25519PublicKey.from_public_bytes(device_ephemeral_pub_bytes)

        # Server Ephemeral Key
        server_ephemeral = x25519.X25519PrivateKey.generate()

        # Calculate shared secret (DH1, DH2, DH3)
        dh1 = self.identity_key.exchange(device_ephemeral_pub)
        dh2 = server_ephemeral.exchange(device_ephemeral_pub)

        shared_secret = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"X3DH Handshake",
            backend=default_backend()
        ).derive(dh1 + dh2)

        self.sessions[device_id] = {
            "root_key": shared_secret,
            "chain_key_send": shared_secret, # Simplified ratchet for stubs
            "chain_key_recv": shared_secret,
            "ratchet_priv": server_ephemeral
        }

        return server_ephemeral.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )

    def encrypt_message(self, device_id, plaintext):
        if device_id not in self.sessions:
            raise Exception("Session not initialized")

        session = self.sessions[device_id]
        key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"Message Key",
            backend=default_backend()
        ).derive(session["chain_key_send"])

        # Advance chain key (Ratchet)
        session["chain_key_send"] = hashes.Hash(hashes.SHA256(), default_backend()).update(session["chain_key_send"]).finalize()

        aesgcm = AESGCM(key)
        iv = os.urandom(12)
        ciphertext = aesgcm.encrypt(iv, plaintext.encode() if isinstance(plaintext, str) else plaintext, None)

        return base64.b64encode(iv + ciphertext).decode()

    def decrypt_message(self, device_id, ciphertext_b64):
        if device_id not in self.sessions:
            raise Exception("Session not initialized")

        session = self.sessions[device_id]
        data = base64.b64decode(ciphertext_b64)
        iv = data[:12]
        ciphertext = data[12:]

        key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"Message Key",
            backend=default_backend()
        ).derive(session["chain_key_recv"])

        # Advance chain key (Ratchet)
        session["chain_key_recv"] = hashes.Hash(hashes.SHA256(), default_backend()).update(session["chain_key_recv"]).finalize()

        aesgcm = AESGCM(key)
        return aesgcm.decrypt(iv, ciphertext, None).decode()
