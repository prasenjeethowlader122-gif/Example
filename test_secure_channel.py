
import unittest
import os
from core.secure_channel import SecureChannel
from cryptography.hazmat.primitives.asymmetric import x25519

class TestSecureChannel(unittest.TestCase):

    def test_double_ratchet_handshake(self):
        shared_secret = os.urandom(32)

        alice = SecureChannel()
        bob = SecureChannel()

        bob_ratchet_priv = x25519.X25519PrivateKey.generate()
        bob_ratchet_pub = bob_ratchet_priv.public_key()

        # Initialization
        bob.initialize_as_bob(shared_secret, bob_ratchet_priv)
        alice.initialize_as_alice(shared_secret, bob_ratchet_pub)

        # Alice sends to Bob
        msg1_plain = b"Hello Bob, this is Alice"
        msg1_enc = alice.encrypt(msg1_plain)

        msg1_dec = bob.decrypt(msg1_enc)
        self.assertEqual(msg1_plain, msg1_dec)

        # Bob sends to Alice
        msg2_plain = b"Hi Alice, I received your message"
        msg2_enc = bob.encrypt(msg2_plain)

        msg2_dec = alice.decrypt(msg2_enc)
        self.assertEqual(msg2_plain, msg2_dec)

        # Multiple messages
        for i in range(5):
            p = f"Alice message {i}".encode()
            e = alice.encrypt(p)
            d = bob.decrypt(e)
            self.assertEqual(p, d)

if __name__ == '__main__':
    unittest.main()
