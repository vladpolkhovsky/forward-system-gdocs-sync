"""
Google Sheets Sync Service - HTTP сервер с Flask
"""
import os
import json
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import List, Optional
from dotenv import load_dotenv
from flask import Flask, request, jsonify

import gspread
from google.oauth2.service_account import Credentials


app = Flask(__name__)

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# DTO для заказа
@dataclass
class OrderDto:
    """Data Transfer Object для заказа"""
    order_number: Optional[str] = None
    order_stage: Optional[str] = None
    deadline_for_author: Optional[str] = None
    deadline: Optional[str] = None


def get_google_credentials() -> dict:
    """Get Google credentials from environment variable"""
    credentials_json = os.environ.get('GOOGLE_CREDENTIALS_JSON')
    if not credentials_json:
        raise RuntimeError("GOOGLE_CREDENTIALS_JSON not set")
    return json.loads(credentials_json)


def get_sheets_client():
    """Get Google Sheets client"""
    credentials = get_google_credentials()
    spreadsheet_id = os.environ.get('SPREADSHEET_ID', '')
    
    if not spreadsheet_id:
        raise RuntimeError("SPREADSHEET_ID not set")
    
    # Получаем имя листа из переменной окружения WRITERLINK_DATA_SHEET
    # По умолчанию используется "WriterLink-Data"
    sheet_name = os.environ.get('WRITERLINK_DATA_SHEET', 'WriterLink-Data')
    
    # Define the required scopes for Google Sheets API
    scopes = ['https://www.googleapis.com/auth/spreadsheets']
    
    # Create credentials with explicit scopes
    creds = Credentials.from_service_account_info(credentials, scopes=scopes)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(spreadsheet_id)
    
    # Получаем конкретный лист по имени
    return spreadsheet.worksheet(sheet_name)


@app.route('/api/gsync/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy'})


@app.route('/api/gsync/apply', methods=['POST'])
def receive_dto():
    """Receive and write DTO to Google Sheets"""
    try:
        sheet = get_sheets_client()
        
        # Получаем данные из тела запроса (ожидаем массив JSON объектов OrderDto)
        request_data = request.get_json()

        # Format: YYYY-MM-DD HH:MM:SS
        string_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Заголовки таблицы
        headers = ['№', 'Стадия заказа', 'срок для автора', 'дедлайн', f'Обновлено: {string_date}']
        
        # Список для данных таблицы
        table_data = [headers]
        
        if request_data and isinstance(request_data, list):
            # Преобразуем каждый JSON объект в OrderDto и добавляем в таблицу
            for item in request_data:
                order = OrderDto(
                    order_number=item.get('techNumber'),
                    order_stage=item.get('status') or '',
                    deadline_for_author=item.get('authorDeadline'),
                    deadline=item.get('deadline')
                )
                # Добавляем строку в таблицу
                row = [
                    order.order_number,
                    order.order_stage,
                    order.deadline_for_author,
                    order.deadline
                ]
                # Пишем данные
                table_data.append(row)
        
        # Очищаем весь лист перед записью
        sheet.clear()

        # Записываем все данные в таблицу
        if len(table_data) > 1:
            sheet.update('A1', table_data)
        else:
            # Если данных нет - записываем только заголовки
            sheet.update('A1', [headers])
        
        return jsonify({'status': 'success', 'rows_written': len(table_data) - 1})
        
    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

load_dotenv()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 9095))
    app.run(host='0.0.0.0', port=port)