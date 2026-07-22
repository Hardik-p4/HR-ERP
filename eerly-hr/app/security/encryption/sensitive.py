"""
Encryption Utility for Sensitive Fields (Encryption at Rest)

TLS ASSUMPTION (Encryption in Transit):
Eerly HR relies on the platform infrastructure to enforce encryption in transit. 
It is assumed that:
1. All client-to-API requests are encrypted via HTTPS (TLS 1.2 or 1.3).
2. All database connections to PostgreSQL utilize SSL/TLS (e.g., using `sslmode=require` in Postgres connection strings).
3. All internal communications between Eerly HR, Redis, and Celery run within a secure network overlay (e.g., WireGuard, IPsec) or utilize TLS-encrypted tunnels.

This file provides field-level encryption at rest for highly sensitive data points 
(e.g., salary figures, bank credentials, national IDs) before persisting them to the database.
"""

from cryptography.fernet import Fernet
from app.config.settings import settings

# Initialize Fernet cipher block with 32-byte key
_fernet = Fernet(settings.ENCRYPTION_KEY.encode())

def encrypt_value(value: str) -> str:
    """Encrypts a plain text string into an encrypted cipher text string."""
    if not value:
        return value
    return _fernet.encrypt(value.encode("utf-8")).decode("utf-8")

def decrypt_value(encrypted_value: str) -> str:
    """Decrypts an encrypted cipher text string back into plain text."""
    if not encrypted_value:
        return encrypted_value
    return _fernet.decrypt(encrypted_value.encode("utf-8")).decode("utf-8")
