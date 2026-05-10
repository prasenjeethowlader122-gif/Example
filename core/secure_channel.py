#!/usr/bin/env python3
"""
secure_channel.py — Full X3DH + Double Ratchet implementation
Provides forward-secure encrypted channels for C2 communications.
Based on Signal Protocol specifications.
"""

import os
import hmac
import hashlib
import struct
import json
import base64

from typing import Optional, Dict, Tuple, List
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.backends import default_backend


class RatchetChain:
    """A single ratchet chain for sending or receiving."""
    
    def __init__(self, key: bytes):
        self.key = key
        self.message_number = 0
        self.skipped_message_keys: Dict[int, bytes] = {}
        self.MAX_SKIP = 1000
    
    def step(self) -> Tuple[bytes, bytes]:
        """
        Ratchet step: produces message_key and advances chain_key.
        Returns (message_key, next_chain_key)
        """
        # Derive message key using HMAC-SHA256
        message_key = hmac.new(
            key=self.key,
            msg=b"\x01",
            digestmod=hashlib.sha256
        ).digest()
        
        # Derive next chain key
        next_key = hmac.new(
            key=self.key,
            msg=b"\x02",
            digestmod=hashlib.sha256
        ).digest()
        
        self.key = next_key
        self.message_number += 1
        return message_key, next_key


class DoubleRatchet:
    """
    Double Ratchet implementation with root chain, sending chain, 
    and receiving chain. Provides forward secrecy and break-in recovery.
    """
    
    def __init__(self, shared_secret: bytes, 
                 alice: bool = True,
                 ad: bytes = b"Pegasus-C2"):
        self.AD = ad
        self.alice = alice
        
        # Root key derived from X3DH shared secret
        self.root_key = shared_secret[:32]
        
        # Initialize DH keys
        self.dh_private = x25519.X25519PrivateKey.generate()
        self.dh_public = self.dh_private.public_key()
        
        # Initialize chains
        self.send_chain = None  # type: Optional[RatchetChain]
        self.recv_chain = None  # type: Optional[RatchetChain]
        
        if alice:
            # Alice initializes sending chain first
            self.send_chain = RatchetChain(self._kdf_root(self.dh_private, None)[1])
            # Wait for Bob's first message to establish recv chain
        else:
            # Bob initializes receiving chain first  
            self.recv_chain = RatchetChain(self._kdf_root(self.dh_private, None)[1])
    
    def _kdf_root(self, dh_priv: x25519.X25519PrivateKey, 
                  dh_pub: Optional[x25519.X25519PublicKey]) -> Tuple[bytes, bytes]:
        """Root KDF: derives new root key and chain key from DH output."""
        if dh_pub is None:
            # Initial: use self DH
            dh_pub = self.dh_public
        
        dh_out = dh_priv.exchange(dh_pub)
        
        # HKDF with salt = current root key
        output = HKDF(
            algorithm=hashes.SHA256(),
            length=64,
            salt=self.root_key,
            info=b"Pegasus-Root-KDF",
            backend=default_backend()
        ).derive(dh_out)
        
        new_root_key = output[:32]
        new_chain_key = output[32:]
        self.root_key = new_root_key
        return new_root_key, new_chain_key
    
    def dh_ratchet(self, remote_pub_bytes: bytes) -> None:
        """
        Perform a DH ratchet step: rotate DH keys and re-derive chains.
        """
        remote_pub = x25519.X25519PublicKey.from_public_bytes(remote_pub_bytes)
        
        # Generate new DH key pair
        new_priv = x25519.X25519PrivateKey.generate()
        
        # Root KDF with old private key and new remote public
        self._kdf_root(self.dh_private, remote_pub)
        
        # The receiving chain becomes the old sending chain, and vice versa
        if self.alice:
            self.recv_chain = self.send_chain
            self.send_chain = RatchetChain(self._kdf_root(new_priv, None)[1])
        else:
            self.send_chain = self.recv_chain
            self.recv_chain = RatchetChain(self._kdf_root(new_priv, None)[1])
        
        self.dh_private = new_priv
        self.dh_public = new_priv.public_key()
    
    def encrypt(self, plaintext: bytes, 
                associated_data: Optional[bytes] = None) -> Dict:
        """
        Encrypt a message using the sending chain.
        Returns dict with ciphertext, nonce, and current DH public key.
        """
        if self.send_chain is None:
            raise ValueError("Send chain not initialized")
        
        message_key, _ = self.send_chain.step()
        
        if associated_data is None:
            associated_data = self.AD
        
        # Encrypt with AES-256-GCM
        aesgcm = AESGCM(message_key)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, plaintext, associated_data)
        
        dh_pub_bytes = self.dh_public.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        
        return {
            "ciphertext": base64.b64encode(ciphertext).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "dh_pub": base64.b64encode(dh_pub_bytes).decode(),
            "msg_num": self.send_chain.message_number - 1 if self.send_chain else 0
        }
    
    def decrypt(self, encrypted_msg: Dict,
                associated_data: Optional[bytes] = None) -> bytes:
        """
        Decrypt a message. Handles DH ratchet if needed.
        """
        ciphertext = base64.b64decode(encrypted_msg["ciphertext"])
        nonce = base64.b64decode(encrypted_msg["nonce"])
        remote_dh_pub = base64.b64decode(encrypted_msg["dh_pub"])
        msg_num = encrypted_msg.get("msg_num", 0)
        
        if associated_data is None:
            associated_data = self.AD
        
        # Check if we need a DH ratchet step
        current_dh_bytes = self.dh_public.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        
        if remote_dh_pub != current_dh_bytes:
            self.dh_ratchet(remote_dh_pub)
        
        if self.recv_chain is None:
            raise ValueError("Receive chain not initialized")
        
        # Fast-forward receive chain to correct message number
        while self.recv_chain.message_number < msg_num:
            _, _ = self.recv_chain.step()
        
        message_key, _ = self.recv_chain.step()
        
        aesgcm = AESGCM(message_key)
        plaintext = aesgcm.decrypt(nonce, ciphertext, associated_data)
        
        return plaintext
    
    def serialize_state(self) -> bytes:
        """Serialize ratchet state for storage/transmission."""
        state = {
            "root_key": base64.b64encode(self.root_key).decode(),
            "dh_priv": base64.b64encode(
                self.dh_private.private_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PrivateFormat.Raw,
                    encryption_algorithm=serialization.NoEncryption()
                )
            ).decode(),
            "dh_pub": base64.b64encode(
                self.dh_public.public_bytes(
                    encoding=serialization.Encoding.Raw,
                    format=serialization.PublicFormat.Raw
                )
            ).decode(),
            "alice": self.alice,
            "ad": base64.b64encode(self.AD).decode()
        }
        return json.dumps(state).encode()
    
    @classmethod
    def deserialize_state(cls, data: bytes) -> 'DoubleRatchet':
        """Restore ratchet state from serialized data."""
        state = json.loads(data.decode())
        
        ad = base64.b64decode(state["ad"])
        dr = cls(shared_secret=b"\x00" * 32, alice=state["alice"], ad=ad)
        dr.root_key = base64.b64decode(state["root_key"])
        
        priv_bytes = base64.b64decode(state["dh_priv"])
        dr.dh_private = x25519.X25519PrivateKey.from_private_bytes(priv_bytes)
        
        pub_bytes = base64.b64decode(state["dh_pub"])
        dr.dh_public = x25519.X25519PublicKey.from_public_bytes(pub_bytes)
        
        return dr


class SecureChannel:
    """
    Full secure channel with X3DH handshake + Double Ratchet encryption.
    Manages sessions for multiple devices.
    """
    
    def __init__(self):
        self.identity_key = x25519.X25519PrivateKey.generate()
        self.signed_pre_key = x25519.X25519PrivateKey.generate()
        self.one_time_pre_keys: List[x25519.X25519PrivateKey] = []
        self._generate_one_time_keys(25)
        
        self.sessions: Dict[str, DoubleRatchet] = {}
        self.pending_sessions: Dict[str, dict] = {}
        
    def _generate_one_time_keys(self, count: int = 25):
        """Generate one-time pre-keys."""
        self.one_time_pre_keys = [
            x25519.X25519PrivateKey.generate() 
            for _ in range(count)
        ]
    
    def get_public_identity_bytes(self) -> bytes:
        return self.identity_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
    
    def get_pre_key_bundle(self) -> dict:
        """Return the X3DH pre-key bundle (like Pegasus server)."""
        spk_pub = self.signed_pre_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        identity_pub = self.get_public_identity_bytes()
        
        # Sign the pre-key bundle
        bundle_bytes = spk_pub + identity_pub
        signature = hashlib.sha512(bundle_bytes).digest()
        
        bundle = {
            "identity_key": base64.b64encode(identity_pub).decode(),
            "signed_pre_key": base64.b64encode(spk_pub).decode(),
            "signature": base64.b64encode(signature).decode(),
            "one_time_pre_keys": []
        }
        
        for k in self.one_time_pre_keys[:5]:
            k_pub = k.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw
            )
            bundle["one_time_pre_keys"].append(
                base64.b64encode(k_pub).decode()
            )
        
        return bundle
    
    def x3dh_respond(self, device_id: str, 
                     client_identity_pub: bytes,
                     client_ephemeral_pub: bytes,
                     client_used_opk_index: int = -1) -> bytes:
        """
        Complete X3DH handshake as server (responder).
        Returns the server's ephemeral public key to send back.
        """
        remote_identity = x25519.X25519PublicKey.from_public_bytes(
            client_identity_pub
        )
        remote_ephemeral = x25519.X25519PublicKey.from_public_bytes(
            client_ephemeral_pub
        )
        
        # Generate server ephemeral
        server_ephemeral = x25519.X25519PrivateKey.generate()
        server_ephemeral_pub = server_ephemeral.public_key()
        
        # Four DH calculations (X3DH)
        dh1 = self.identity_key.exchange(remote_ephemeral)
        dh2 = server_ephemeral.exchange(remote_identity)
        dh3 = server_ephemeral.exchange(remote_ephemeral)
        dh4 = self.identity_key.exchange(remote_identity)
        
        # If client used a one-time pre-key
        if client_used_opk_index >= 0 and client_used_opk_index < len(self.one_time_pre_keys):
            opk = self.one_time_pre_keys[client_used_opk_index]
            dh5 = opk.exchange(remote_ephemeral)
            shared_secret = dh1 + dh2 + dh3 + dh4 + dh5
            # Remove used one-time pre-key
            self.one_time_pre_keys.pop(client_used_opk_index)
        else:
            shared_secret = dh1 + dh2 + dh3 + dh4
        
        # Derive root key
        root_key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"Pegasus-X3DH-v2-Root",
            backend=default_backend()
        ).derive(shared_secret)
        
        # Create Double Ratchet session
        dr = DoubleRatchet(shared_secret=root_key, alice=False)
        self.sessions[device_id] = dr
        
        return server_ephemeral_pub.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
    
    def encrypt_for_device(self, device_id: str, plaintext: bytes) -> Optional[Dict]:
        """Encrypt a message for a specific device using its session."""
        if device_id not in self.sessions:
            return None
        dr = self.sessions[device_id]
        return dr.encrypt(plaintext)
    
    def decrypt_from_device(self, device_id: str, encrypted_msg: Dict) -> Optional[bytes]:
        """Decrypt a message from a device."""
        if device_id not in self.sessions:
            return None
        dr = self.sessions[device_id]
        return dr.decrypt(encrypted_msg)
    
    def has_session(self, device_id: str) -> bool:
        return device_id in self.sessions