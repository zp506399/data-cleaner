"""
DataScrub ID 生成策略模块
支持 UUID, UUID_NO_DASH, SNOWFLAKE, CUSTOM 四种策略
"""
import time
import uuid
import threading
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Callable, Dict, Optional


class IdStrategy(Enum):
    """ID 生成策略枚举"""
    UUID = "uuid"
    UUID_NO_DASH = "uuid_no_dash"
    SNOWFLAKE = "snowflake"
    CUSTOM = "custom"


class BaseIdGenerator(ABC):
    """ID 生成器抽象基类"""

    @abstractmethod
    def generate(self, **kwargs) -> str:
        """生成一个 ID"""
        pass

    @property
    @abstractmethod
    def strategy(self) -> IdStrategy:
        """返回当前策略类型"""
        pass


class UuidGenerator(BaseIdGenerator):
    """UUID 生成器 (带连字符的标准格式)"""

    def generate(self, **kwargs) -> str:
        return str(uuid.uuid4())

    @property
    def strategy(self) -> IdStrategy:
        return IdStrategy.UUID


class UuidNoDashGenerator(BaseIdGenerator):
    """UUID 生成器 (无连字符)"""

    def generate(self, **kwargs) -> str:
        return uuid.uuid4().hex

    @property
    def strategy(self) -> IdStrategy:
        return IdStrategy.UUID_NO_DASH


class SnowflakeGenerator(BaseIdGenerator):
    """
    Snowflake ID 生成器

    结构: 1(符号位) + 41(时间戳) + 10(机器ID) + 12(序列号) = 64 bit
    - 时间戳: 毫秒级, 相对于自定义纪元 (2024-01-01)
    - 机器ID: 0-1023 (可配置)
    - 序列号: 0-4095 (同一毫秒内的序列)

    支持多线程安全。
    """

    # 起始纪元: 2024-01-01 00:00:00 UTC
    EPOCH = 1704067200000

    # 位数分配
    TIMESTAMP_BITS = 41
    MACHINE_ID_BITS = 10
    SEQUENCE_BITS = 12

    # 最大值
    MAX_MACHINE_ID = (1 << MACHINE_ID_BITS) - 1  # 1023
    MAX_SEQUENCE = (1 << SEQUENCE_BITS) - 1       # 4095

    def __init__(self, machine_id: int = 0):
        if machine_id < 0 or machine_id > self.MAX_MACHINE_ID:
            raise ValueError(
                f"machine_id 必须在 0-{self.MAX_MACHINE_ID} 之间, "
                f"当前: {machine_id}"
            )
        self._machine_id = machine_id
        self._sequence = 0
        self._last_timestamp = -1
        self._lock = threading.Lock()

    @property
    def strategy(self) -> IdStrategy:
        return IdStrategy.SNOWFLAKE

    def generate(self, **kwargs) -> str:
        """生成 Snowflake ID (字符串形式)"""
        with self._lock:
            timestamp = self._current_timestamp()

            if timestamp < self._last_timestamp:
                # 时钟回拨, 等待追上
                offset = self._last_timestamp - timestamp
                if offset <= 5:
                    time.sleep(offset / 1000.0)
                    timestamp = self._current_timestamp()
                else:
                    raise RuntimeError(
                        f"时钟回拨过大: {offset}ms, 拒绝生成 ID"
                    )

            if timestamp == self._last_timestamp:
                self._sequence = (self._sequence + 1) & self.MAX_SEQUENCE
                if self._sequence == 0:
                    # 序列溢出, 等待下一毫秒
                    timestamp = self._wait_next_millis(self._last_timestamp)
            else:
                self._sequence = 0

            self._last_timestamp = timestamp

            snowflake_id = (
                ((timestamp - self.EPOCH) << (self.MACHINE_ID_BITS + self.SEQUENCE_BITS))
                | (self._machine_id << self.SEQUENCE_BITS)
                | self._sequence
            )

            return str(snowflake_id)

    @staticmethod
    def _current_timestamp() -> int:
        """获取当前时间戳 (毫秒)"""
        return int(time.time() * 1000)

    def _wait_next_millis(self, last_timestamp: int) -> int:
        """等待到下一毫秒"""
        timestamp = self._current_timestamp()
        while timestamp <= last_timestamp:
            time.sleep(0.001)
            timestamp = self._current_timestamp()
        return timestamp

    @staticmethod
    def parse(snowflake_id: str) -> Dict[str, int]:
        """
        解析 Snowflake ID

        Returns:
            Dict: {"timestamp": int, "machine_id": int, "sequence": int}
        """
        sid = int(snowflake_id)
        sequence = sid & SnowflakeGenerator.MAX_SEQUENCE
        machine_id = (sid >> SnowflakeGenerator.SEQUENCE_BITS) & SnowflakeGenerator.MAX_MACHINE_ID
        timestamp_ms = sid >> (SnowflakeGenerator.MACHINE_ID_BITS + SnowflakeGenerator.SEQUENCE_BITS)
        timestamp = timestamp_ms + SnowflakeGenerator.EPOCH

        return {
            "timestamp": timestamp,
            "machine_id": machine_id,
            "sequence": sequence,
        }


class CustomGenerator(BaseIdGenerator):
    """
    自定义 ID 生成器

    接受用户自定义的生成函数, 灵活度最高。
    """

    def __init__(self, generator_func: Optional[Callable[..., str]] = None):
        """
        Args:
            generator_func: 自定义 ID 生成函数, 接受 **kwargs 返回 str
        """
        self._generator_func = generator_func or self._default_generator

    @property
    def strategy(self) -> IdStrategy:
        return IdStrategy.CUSTOM

    def generate(self, **kwargs) -> str:
        """使用自定义函数生成 ID"""
        return self._generator_func(**kwargs)

    @staticmethod
    def _default_generator(**kwargs) -> str:
        """默认自定义生成器: 时间戳 + 随机后缀"""
        import random
        ts = int(time.time() * 1000)
        suffix = random.randint(1000, 9999)
        return f"{ts}{suffix}"


class IdGeneratorFactory:
    """ID 生成器工厂"""

    _generators: Dict[IdStrategy, BaseIdGenerator] = {}
    _custom_func: Optional[Callable[..., str]] = None
    _machine_id: int = 0

    @classmethod
    def configure(
        cls,
        machine_id: int = 0,
        custom_func: Optional[Callable[..., str]] = None,
    ) -> None:
        """
        全局配置 ID 生成器

        Args:
            machine_id: Snowflake 机器 ID
            custom_func: 自定义 ID 生成函数
        """
        cls._machine_id = machine_id
        cls._custom_func = custom_func
        cls._generators.clear()  # 清除缓存, 下次获取时重新创建

    @classmethod
    def get_generator(cls, strategy: IdStrategy) -> BaseIdGenerator:
        """
        获取指定策略的 ID 生成器 (带缓存)

        Args:
            strategy: ID 生成策略

        Returns:
            BaseIdGenerator: ID 生成器实例
        """
        if strategy not in cls._generators:
            if strategy == IdStrategy.UUID:
                cls._generators[strategy] = UuidGenerator()
            elif strategy == IdStrategy.UUID_NO_DASH:
                cls._generators[strategy] = UuidNoDashGenerator()
            elif strategy == IdStrategy.SNOWFLAKE:
                cls._generators[strategy] = SnowflakeGenerator(
                    machine_id=cls._machine_id
                )
            elif strategy == IdStrategy.CUSTOM:
                cls._generators[strategy] = CustomGenerator(
                    generator_func=cls._custom_func
                )
            else:
                raise ValueError(f"不支持的 ID 策略: {strategy}")

        return cls._generators[strategy]

    @classmethod
    def generate(cls, strategy: IdStrategy = IdStrategy.UUID, **kwargs) -> str:
        """
        快捷方法: 使用指定策略生成 ID

        Args:
            strategy: ID 生成策略
            **kwargs: 传递给生成器的额外参数

        Returns:
            str: 生成的 ID
        """
        return cls.get_generator(strategy).generate(**kwargs)
