import os
import aiofiles
import secrets
from typing import Optional
from fastapi import UploadFile, HTTPException, status
from app.core.config import settings


def generate_filename(original_filename: str) -> str:
    random_hex = secrets.token_hex(8)
    _, ext = os.path.splitext(original_filename)
    return f"{random_hex}{ext.lower()}"


def validate_file_extension(filename: str) -> bool:
    _, ext = os.path.splitext(filename)
    return ext.lower().lstrip(".") in settings.allowed_extensions_list


async def save_upload_file(upload_file: UploadFile, sub_dir: str = "") -> str:
    upload_dir = settings.UPLOAD_DIR
    if sub_dir:
        upload_dir = os.path.join(upload_dir, sub_dir)

    os.makedirs(upload_dir, exist_ok=True)

    if not validate_file_extension(upload_file.filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件类型，仅支持: {', '.join(settings.allowed_extensions_list)}",
        )

    contents = await upload_file.read()
    if len(contents) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件过大，最大允许: {settings.MAX_UPLOAD_SIZE // 1024 // 1024}MB",
        )

    filename = generate_filename(upload_file.filename)
    file_path = os.path.join(upload_dir, filename)

    async with aiofiles.open(file_path, "wb") as out_file:
        await out_file.write(contents)

    return file_path.replace("\\", "/")
