"""
DataScrub 密码加密工具模块
使用 Fernet 对称加密保护数据库密码等敏感信息
"""
import os
import base64
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# 敏感字段名列表（需要加密/脱敏的字段）
SENSITIVE_FIELDS = {"password", "passwd", "secret", "token", "api_key", "access_key"}

# 默认加密密钥（仅用于开发环境，生产环境应通过环境变量设置）
_DEFAULT_KEY = "datascrub-dev-fernet-key-change-in-production-32b!"

_fernet_instance = None


def _get_fernet_key() -> bytes:
    """
    获取 Fernet 加密密钥。

    优先从环境变量 ENCRYPTION_KEY 读取，
    否则使用默认密钥（仅用于开发环境）。
    """
    key_str = os.getenv("ENCRYPTION_KEY", _DEFAULT_KEY)
    # Fernet 需要 32 字节 base64 编码的密钥
    # 使用 SHA256 派生固定长度密钥
    import hashlib
    digest = hashlib.sha256(key_str.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _get_fernet():
    """获取 Fernet 实例（懒加载单例）"""
    global _fernet_instance
    if _fernet_instance is None:
        try:
            from cryptography.fernet import Fernet
            _fernet_instance = Fernet(_get_fernet_key())
        except ImportError:
            raise ImportError(
                "加密功能需要 cryptography 包，请运行: pip install cryptography"
            )
    return _fernet_instance


def encrypt_value(plain_text: str) -> str:
    """
    加密字符串值

    Args:
        plain_text: 明文字符串

    Returns:
        str: 加密后的字符串（带前缀标识）
    """
    if not plain_text:
        return plain_text
    f = _get_fernet()
    encrypted = f.encrypt(plain_text.encode("utf-8"))
    return f"enc:{encrypted.decode('utf-8')}"


def decrypt_value(encrypted_text: str) -> str:
    """
    解密字符串值

    Args:
        encrypted_text: 加密后的字符串（带 enc: 前缀）

    Returns:
        str: 解密后的明文字符串
    """
    if not encrypted_text or not encrypted_text.startswith("enc:"):
        return encrypted_text
    f = _get_fernet()
    try:
        decrypted = f.decrypt(encrypted_text[4:].encode("utf-8"))
        return decrypted.decode("utf-8")
    except Exception as e:
        logger.error(f"解密失败: {e}")
        return encrypted_text


def encrypt_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    加密配置字典中的敏感字段

    Args:
        config: 原始配置字典

    Returns:
        Dict: 加密后的配置字典（副本）
    """
    if not config:
        return config
    result = dict(config)
    for key in result:
        if key.lower() in SENSITIVE_FIELDS and isinstance(result[key], str):
            value = result[key]
            if value and not value.startswith("enc:"):
                result[key] = encrypt_value(value)
    return result


def decrypt_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    解密配置字典中的敏感字段

    Args:
        config: 加密的配置字典

    Returns:
        Dict: 解密后的配置字典（副本）
    """
    if not config:
        return config
    result = dict(config)
    for key in result:
        if key.lower() in SENSITIVE_FIELDS and isinstance(result[key], str):
            result[key] = decrypt_value(result[key])
    return result


def mask_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    脱敏配置字典中的敏感字段（用于 API 响应）

    Args:
        config: 原始配置字典

    Returns:
        Dict: 脱敏后的配置字典（副本），敏感字段显示为 ***
    """
    if not config:
        return config
    result = dict(config)
    for key in result:
        if key.lower() in SENSITIVE_FIELDS:
            result[key] = "***"
    return result
