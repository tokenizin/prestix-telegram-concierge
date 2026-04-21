"""Prestix Concierge Bot - Audio Transcoding

Handles conversion between Telegram's audio formats (Opus/OGG) and
OpenAI Realtime API format (PCM16 mono 24kHz).
"""
import asyncio
import subprocess
import io
import numpy as np
from typing import AsyncGenerator
import structlog

log = structlog.get_logger()


async def transcode_ogg_to_pcm16(ogg_data: bytes, sample_rate: int = 24000) -> bytes:
    """Convert OGG Opus audio to PCM16 mono 24kHz.
    
    Args:
        ogg_data: Raw OGG/Opus audio bytes from Telegram
        sample_rate: Target sample rate (default 24000 for OpenAI Realtime)
    
    Returns:
        PCM16 mono audio bytes
    """
    process = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-i", "pipe:0",
        "-ac", "1",  # mono
        "-ar", str(sample_rate),
        "-acodec", "pcm_s16le",
        "-f", "s16le",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    
    stdout, stderr = await process.communicate(input=ogg_data)
    
    if process.returncode != 0:
        log.error("ffmpeg_ogg_to_pcm.error", stderr=stderr.decode())
        raise RuntimeError(f"FFmpeg conversion failed: {stderr.decode()}")
    
    return stdout


async def transcode_pcm16_to_ogg(
    pcm_data: bytes, 
    sample_rate: int = 24000,
    bitrate: int = 128000
) -> bytes:
    """Convert PCM16 mono audio to OGG Opus.
    
    Args:
        pcm_data: Raw PCM16 audio bytes
        sample_rate: Source sample rate
        bitrate: Target bitrate for Opus
    
    Returns:
        OGG/Opus audio bytes
    """
    process = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-ar", str(sample_rate),
        "-ac", "1",
        "-f", "s16le",
        "-i", "pipe:0",
        "-acodec", "libopus",
        "-b:a", str(bitrate),
        "-f", "ogg",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    
    stdout, stderr = await process.communicate(input=pcm_data)
    
    if process.returncode != 0:
        log.error("ffmpeg_pcm_to_ogg.error", stderr=stderr.decode())
        raise RuntimeError(f"FFmpeg conversion failed: {stderr.decode()}")
    
    return stdout


async def stream_audio_chunks(
    pcm_data: bytes,
    chunk_size: int = 4096,
) -> AsyncGenerator[bytes, None]:
    """Split PCM audio into chunks for streaming.
    
    Args:
        pcm_data: Raw PCM16 audio
        chunk_size: Size of each chunk in bytes
    
    Yields:
        Audio chunks
    """
    for i in range(0, len(pcm_data), chunk_size):
        yield pcm_data[i:i + chunk_size]


def bytes_to_numpy(pcm_data: bytes) -> np.ndarray:
    """Convert PCM16 bytes to numpy array.
    
    Args:
        pcm_data: Raw PCM16 audio bytes
    
    Returns:
        Int16 numpy array
    """
    return np.frombuffer(pcm_data, dtype=np.int16)


def numpy_to_bytes(audio: np.ndarray) -> bytes:
    """Convert numpy array to PCM16 bytes.
    
    Args:
        audio: Int16 numpy array
    
    Returns:
        PCM16 audio bytes
    """
    return audio.astype(np.int16).tobytes()


async def convert_telegram_voice(
    voice_file_path: str,
) -> bytes:
    """Download and convert a Telegram voice message to PCM16 24kHz.
    
    Args:
        voice_file_path: Path to save temporary voice file
    
    Returns:
        PCM16 mono 24kHz audio bytes
    """
    # Read the downloaded OGG file
    with open(voice_file_path, "rb") as f:
        ogg_data = f.read()
    
    # Convert to PCM16
    return await transcode_ogg_to_pcm16(ogg_data, sample_rate=24000)


async def prepare_voice_response(
    pcm_data: bytes,
) -> bytes:
    """Convert PCM16 response audio to OGG for Telegram.
    
    Args:
        pcm_data: PCM16 audio from OpenAI Realtime
    
    Returns:
        OGG/Opus audio bytes for Telegram
    """
    return await transcode_pcm16_to_ogg(pcm_data, sample_rate=24000)
