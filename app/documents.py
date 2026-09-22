"""Bounded local extraction of office documents; never execute embedded content."""
import base64
import hashlib
import io
import re
from pathlib import Path
import zipfile

MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_TEXT_BYTES = 18000
MAX_FILES = 12


def extract_document(filename, data):
    suffix = Path(filename).suffix.lower()
    if suffix not in {'.pdf', '.docx', '.xlsx', '.txt', '.md'}:
        raise ValueError('支持 PDF、DOCX、XLSX、TXT、MD；旧版 Office 请另存为新格式。')
    if not data or len(data) > MAX_FILE_BYTES:
        raise ValueError('单份文件须为 1 字节至 4 MB。')
    excerpts, warnings = [], []
    def add(span, text):
        text = str(text).strip()
        if text:
            excerpts.append({'quote_span': span, 'text': text})
        if sum(len(x['text'].encode()) for x in excerpts) > MAX_TEXT_BYTES:
            raise ValueError('提取正文超过 18000 UTF-8 字节，请拆分材料；未截断内容。')
    try:
        if suffix in {'.docx', '.xlsx'}:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                entries = z.infolist()
                if len(entries) > 2000 or sum(x.file_size for x in entries) > 24 * 1024 * 1024:
                    raise ValueError('Office 解压内容过大。')
                if any(x.flag_bits & 1 or 'vbaproject' in x.filename.lower() for x in entries):
                    raise ValueError('不支持加密或含宏的文档。')
        if suffix == '.pdf':
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted or len(reader.pages) > 60:
                raise ValueError('PDF 加密或超过 60 页。')
            for i, page in enumerate(reader.pages):
                text = page.extract_text() or ''
                if not text.strip():
                    raise ValueError(f'PDF 第 {i+1} 页没有可提取文本；扫描件请先 OCR，未导入部分材料。')
                add(f'page.{i+1}', text)
        elif suffix == '.docx':
            from docx import Document
            doc = Document(io.BytesIO(data))
            for i, paragraph in enumerate(doc.paragraphs):
                add(f'paragraph.{i+1}', paragraph.text)
            for i, table in enumerate(doc.tables):
                for j, row in enumerate(table.rows):
                    add(f'table.{i+1}.row.{j+1}', ' | '.join(c.text for c in row.cells))
            if doc.inline_shapes:
                warnings.append('文档内图片未提取；请检查是否含关键内容。')
        elif suffix == '.xlsx':
            from openpyxl import load_workbook
            formula_book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
            cached_book = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
            try:
                for sheet in formula_book:
                    sheet.calculate_dimension(force=True)
                    if sheet.max_row * sheet.max_column > 20000:
                        raise ValueError('单个工作表超过 20000 个单元格。')
                    cached = cached_book[sheet.title]
                    for row in sheet:
                        cells = []
                        for cell in row:
                            if cell.value is None:
                                continue
                            value = cell.value
                            if cell.data_type == 'f':
                                value = cached[cell.coordinate].value
                                if value is None:
                                    raise ValueError(f'{sheet.title}!{cell.coordinate} 公式无缓存结果，请在 Excel 重算保存。')
                            cells.append(f'{cell.coordinate}={value}')
                        if cells:
                            add(f'{sheet.title}!{row[0].row}', ' | '.join(cells))
            finally:
                formula_book.close(); cached_book.close()
        else:
            for i, paragraph in enumerate(data.decode('utf-8-sig').split('\n\n')):
                add(f'paragraph.{i+1}', paragraph)
    except ValueError:
        raise
    except Exception as error:
        raise ValueError('文件损坏、加密或格式与扩展名不符，未导入。') from error
    if not excerpts:
        raise ValueError('文档没有可提取的正文。')
    digest = hashlib.sha256(data).hexdigest()
    return {'source_id': 'src.' + digest[:16], 'title': Path(filename).name[:150],
            'filename': Path(filename).name, 'sha256': digest, 'excerpts': excerpts,
            'text': '\n\n'.join(x['text'] for x in excerpts), 'warnings': warnings}


def extract_uploads(files):
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        raise ValueError('每次请选择 1–12 份文档。')
    result = []
    for file in files:
        if not isinstance(file, dict) or not isinstance(file.get('name'), str) or not isinstance(file.get('data'), str):
            raise ValueError('文件数据无效。')
        try:
            data = base64.b64decode(file['data'], validate=True)
        except ValueError:
            raise ValueError('文件编码无效。') from None
        source = extract_document(file['name'], data)
        if source['sha256'] in {s['sha256'] for s in result}:
            raise ValueError('同一文件重复选择，请移除重复项。')
        result.append(source)
    validate_sources(result)
    return result


def validate_sources(sources):
    if not isinstance(sources, list) or not 1 <= len(sources) <= MAX_FILES:
        raise ValueError('请提交 1–12 份材料。')
    for source in sources:
        if (not isinstance(source, dict) or not isinstance(source.get('source_id'), str)
                or not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9._:-]{2,127}', source['source_id'])
                or not isinstance(source.get('title'), str) or not source['title'].strip()
                or not isinstance(source.get('text'), str) or not source['text'].strip()
                or not isinstance(source.get('excerpts'), list) or not source['excerpts']):
            raise ValueError('材料缺少有效正文或来源标识。')
        excerpts = source['excerpts']
        if any(not isinstance(e,dict) or not isinstance(e.get('quote_span'),str) or not e['quote_span'].strip()
               or not isinstance(e.get('text'),str) or not e['text'].strip() for e in excerpts):
            raise ValueError('材料引用位置无效。')
        if len({e['quote_span'] for e in excerpts}) != len(excerpts):
            raise ValueError('材料引用位置重复。')
        if source['text'] != '\n\n'.join(e['text'] for e in excerpts):
            raise ValueError('材料正文与引用内容不一致。')
    if len({s['source_id'] for s in sources}) != len(sources):
        raise ValueError('来源 ID 重复。')
    if sum(len(s['text'].encode()) for s in sources) > MAX_TEXT_BYTES:
        raise ValueError('材料正文合计超过 18000 UTF-8 字节，请缩小本次范围。')
