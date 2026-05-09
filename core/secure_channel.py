import os
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend

class SecureChannel:
    """
    Implements a Double Ratchet-like secure channel for E2E encryption.
    Includes X3DH-style key agreement and per-message key rotation.
    """

    def __init__(self, shared_secret=None):
        self.shared_secret = shared_secret
        self.root_key = shared_secret
        self.sending_chain_key = None
        self.receiving_chain_key = None
        self.sending_ratchet_key = x25519.X25519PrivateKey.generate()
        self.receiving_ratchet_public_key = None
        self.N_send = 0
        self.N_recv = 0
        self.skipped_message_keys = {} # (pubkey, index) -> key

    @staticmethod
    def generate_x25519_keypair():
        private_key = x25519.X25519PrivateKey.generate()
        public_key = private_key.public_key()
        return private_key, public_key

    def kdf_rk(self, rk, dh_out):
        """Root Key KDF."""
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=64,
            salt=None,
            info=b"ratchet-root",
            backend=default_backend()
        )
        output = hkdf.derive(rk + dh_out)
        return output[:32], output[32:]

    def kdf_ck(self, ck):
        """Chain Key KDF."""
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=64,
            salt=None,
            info=b"ratchet-chain",
            backend=default_backend()
        )
        output = hkdf.derive(ck)
        return output[:32], output[32:]

    def initialize_as_alice(self, shared_secret, bob_ratchet_pub_key):
        """Alice initiates the ratchet."""
        self.root_key = shared_secret
        self.receiving_ratchet_public_key = bob_ratchet_pub_key
        # Alice's first sending chain is initialized with DH(Alice_Ratchet, Bob_Ratchet)
        dh_out = self.sending_ratchet_key.exchange(bob_ratchet_pub_key)
        self.root_key, self.sending_chain_key = self.kdf_rk(self.root_key, dh_out)
        self.N_send = 0
        self.N_recv = 0

    def initialize_as_bob(self, shared_secret, bob_ratchet_priv_key):
        """Bob responds to the ratchet."""
        self.root_key = shared_secret
        self.sending_ratchet_key = bob_ratchet_priv_key
        self.sending_chain_key = None
        self.receiving_chain_key = None
        self.N_send = 0
        self.N_recv = 0

    def encrypt(self, plaintext):
        """Encrypt message and rotate sending chain key."""
        if self.sending_chain_key is None:
             raise ValueError("Sending chain not initialized")

        # Derive message key
        self.sending_chain_key, message_key = self.kdf_ck(self.sending_chain_key)

        # Encrypt
        aesgcm = AESGCM(message_key)
        iv = os.urandom(12)
        header = {
            "pub": self.sending_ratchet_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw
            ).hex(),
            "n": self.N_send
        }

        import json
        header_bytes = json.dumps(header).encode()
        ciphertext = aesgcm.encrypt(iv, plaintext, header_bytes)

        self.N_send += 1
        return {
            "header": header,
            "iv": iv.hex(),
            "ciphertext": ciphertext.hex()
        }

    def decrypt(self, msg_dict):
        """Decrypt message and rotate receiving chain key, handling ratcheting."""
        header = msg_dict["header"]
        iv = bytes.fromhex(msg_dict["iv"])
        ciphertext = bytes.fromhex(msg_dict["ciphertext"])
        remote_pub_hex = header["pub"]
        remote_pub = x25519.X25519PublicKey.from_public_bytes(bytes.fromhex(remote_pub_hex))
        n = header["n"]

        # If remote pub key changed, perform DH ratchet step
        if self.receiving_ratchet_public_key is None or remote_pub_hex != self.receiving_ratchet_public_key.public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw).hex():

            # Skip any remaining keys in the current receiving chain
            # (Simplified: in a full implementation we'd store these)

            self.receiving_ratchet_public_key = remote_pub

            # DH Step 1: DH(Alice_Ratchet_Prev, Bob_Ratchet_New) -> Update Root Key & Receive Chain
            dh_out = self.sending_ratchet_key.exchange(self.receiving_ratchet_public_key)
            self.root_key, self.receiving_chain_key = self.kdf_rk(self.root_key, dh_out)

            # DH Step 2: Generate New Ratchet Key and DH(Alice_Ratchet_New, Bob_Ratchet_New) -> Update Root Key & Send Chain
            self.sending_ratchet_key = x25519.X25519PrivateKey.generate()
            dh_out = self.sending_ratchet_key.exchange(self.receiving_ratchet_public_key)
            self.root_key, self.sending_chain_key = self.kdf_rk(self.root_key, dh_out)

            self.N_recv = 0
            self.N_send = 0

        # Advance receiving chain to message N
        while self.N_recv < n:
            self.receiving_chain_key, skipped_key = self.kdf_ck(self.receiving_chain_key)
            # self.skipped_message_keys[(remote_pub_hex, self.N_recv)] = skipped_key
            self.N_recv += 1

        self.receiving_chain_key, message_key = self.kdf_ck(self.receiving_chain_key)
        self.N_recv += 1

        aesgcm = AESGCM(message_key)
        import json
        header_bytes = json.dumps(header).encode()
        plaintext = aesgcm.decrypt(iv, ciphertext, header_bytes)
        return plaintext

def x3dh_handshake_server(server_identity_priv, bob_bundle):
    """
    Simulates the server-side of X3DH.
    Bob (implant) has published: (IKb, SPKb, OPKb)
    Alice (C2) calculates the shared secret.
    """
    # Simplified X3DH
    pass
