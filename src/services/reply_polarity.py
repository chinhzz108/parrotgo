"""Whole-utterance polarity shared by address and fast reply routing."""
import re

YES = re.compile(r'(?:(?:dạ|ừ|ừm|ờ|ờm|vâng)[,\s]+)?(?:đúng(?: rồi)?|đúng cả hai|chuẩn(?: rồi)?|chính xác|đồng ý|oke|ok|ừ|vâng|phải rồi|được)(?:[,\s]+(?:(?:em|anh|chị)(?:\s+ơi)?|ạ|nhé))*[.!]*', re.I)
NO = re.compile(r'(?:dạ\s+)?(?:không|không đúng|không phải|sai(?: rồi)?|nhầm(?: rồi)?|không phải cả hai|cả hai đều sai|đều không đúng|không hủy|đừng hủy)(?:\s+(?:em|ạ|nhé))*[.!]*', re.I)


# CONV-01: hesitant "yes" sounds. Accepted only as an ADDRESS confirmation of a delivered question, never as
# booking, cancellation or other high-impact consent, and never as an address.
SOFT_YES = re.compile(r'(?:dạ\s+)?(?:ừm|ừ hử|ờm|ờ|uh|uhm|um|hm)(?:\s+(?:em|ạ|nhé))*[.!]*', re.I)


def soft_confirm(text):
    return bool(SOFT_YES.fullmatch(str(text or '').strip()))


def polarity(text):
    text = re.sub(r'\s+', ' ', str(text or '')).strip()
    return 'confirm' if YES.fullmatch(text) else 'deny' if NO.fullmatch(text) else None
