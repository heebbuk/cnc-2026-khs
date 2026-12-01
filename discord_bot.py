"""수집 결과를 미리 보거나 승인 후 Discord 웹후크로 보냅니다."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
LICENSES = {
    'CC BY-SA 4.0': 'https://creativecommons.org/licenses/by-sa/4.0/',
    'CC BY-SA 3.0': 'https://creativecommons.org/licenses/by-sa/3.0/',
}


def payload_for(data):
    # 출처와 항목이 빠지거나 Discord 제한을 넘으면 전송하지 않습니다.
    if not isinstance(data, dict):
        raise ValueError('수집 결과는 JSON 객체여야 합니다.')
    title, source, source_url, items = (data.get(k) for k in ('title', 'source_name', 'source_url', 'items'))
    if not all(isinstance(x, str) and x.strip() for x in (title, source, source_url)):
        raise ValueError('제목 또는 출처 정보가 없습니다.')
    if not isinstance(items, list) or len(items) != 5:
        raise ValueError('수집 결과에는 항목 5개가 필요합니다.')
    license_name = data.get('license')
    if license_name is not None and license_name not in LICENSES:
        raise ValueError('확인되지 않은 라이선스입니다.')
    footer = f'출처: {source} | {source_url}'
    if license_name is not None:
        footer += f' | 데이터 가공 | {license_name}: {LICENSES[license_name]}'
    fields = []
    for item in items:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip() for k in ('title', 'detail', 'url')):
            raise ValueError('항목 제목, 설명 또는 링크가 없습니다.')
        fields.append({'name': item['title'], 'value': f"{item['detail']}\n{item['url']}", 'inline': False})
    embed = {'title': title, 'fields': fields, 'footer': {'text': footer}}
    if len(title) > 256 or len(footer) > 2048 or any(len(f['name']) > 256 or len(f['value']) > 1024 for f in fields):
        raise ValueError('메시지가 Discord Embed 길이 제한을 넘습니다.')
    if len(title) + len(footer) + sum(len(f['name']) + len(f['value']) for f in fields) > 6000:
        raise ValueError('메시지가 Discord Embed 전체 길이 제한을 넘습니다.')
    payload = {'embeds': [embed], 'allowed_mentions': {'parse': []}}
    if len(payload['embeds']) != 1 or len(embed['fields']) != len(items):
        raise ValueError('Embed 또는 필드 개수가 일치하지 않습니다.')
    return payload


def webhook_url():
    env_file = ROOT / '.env'
    if env_file.exists():
        value = ''
        for line in env_file.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line.startswith('export '):
                line = line[7:].lstrip()
            key, sep, raw = line.partition('=')
            if sep and key.strip() == 'DISCORD_WEBHOOK_URL':
                value = raw.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                    value = value[1:-1]
                break
    else:
        value = os.environ.get('DISCORD_WEBHOOK_URL', '').strip()
    if not value:
        raise ValueError('웹후크 주소가 없습니다. .env에 DISCORD_WEBHOOK_URL을 넣어 주세요.')
    try:
        parts = urlsplit(value)
    except ValueError:
        raise ValueError('웹후크 주소 형식이 올바르지 않습니다. Discord에서 주소를 확인해 주세요.') from None
    # 리디렉션과 임의 호스트로 비밀 주소가 전송되는 일을 막습니다.
    if parts.scheme != 'https' or parts.netloc not in ('discord.com', 'discordapp.com') or not re.fullmatch(r'/api/webhooks/\d+/[A-Za-z0-9._-]+', parts.path) or parts.query or parts.fragment:
        raise ValueError('웹후크 주소 형식이 올바르지 않습니다. Discord에서 주소를 확인해 주세요.')
    return value


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def send(payload, url):
    # 프로그램과 저장소를 식별할 수 있는 User-Agent를 명시합니다.
    headers = {'Content-Type': 'application/json; charset=utf-8', 'User-Agent': 'cnc-discord-bot/1.0 (https://github.com/heebbuk/cnc-2026-khs)'}
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'), headers=headers, method='POST')
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            status = response.status
        if status not in (200, 204):
            print(f'전송 결과가 불확실합니다 (HTTP {status}). 자동 재전송하지 않습니다.')
            return False
        print(f'Discord가 전송을 접수했습니다 (HTTP {status}). 채널에서 표시를 확인해 주세요.')
        return True
    except HTTPError as error:
        if error.code in (401, 404):
            print(f'전송 실패: HTTP {error.code}. 새 웹후크를 만들고 주소를 갱신해 주세요.', file=sys.stderr)
        elif error.code == 429:
            retry = error.headers.get('Retry-After', '')
            if re.fullmatch(r'\d+(?:\.\d+)?', retry):
                print(f'전송 제한: HTTP 429. {retry}초 후 다시 시도할 수 있습니다. 자동 재전송하지 않습니다.', file=sys.stderr)
            else:
                print('전송 제한: HTTP 429. 대기 시간을 확인하지 못했습니다. 자동 재전송하지 않습니다.', file=sys.stderr)
        else:
            print(f'전송 실패: HTTP {error.code}. 자동 재전송하지 않습니다.', file=sys.stderr)
        return False
    except (URLError, OSError, TimeoutError):
        print('전송 실패 또는 결과 불확실: 네트워크 연결을 확인해 주세요. 자동 재전송하지 않습니다.', file=sys.stderr)
        return False


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Discord 메시지 미리보기 또는 승인 후 전송')
    parser.add_argument('--send', action='store_true', help='실제로 Discord에 전송')
    args = parser.parse_args()
    try:
        data = json.loads((ROOT / 'collected.json').read_text(encoding='utf-8'))
        payload = payload_for(data)
        if not args.send:
            print('미리보기: 실제로 전송하지 않습니다.')
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        return 0 if send(payload, webhook_url()) else 1
    except (ValueError, OSError, TypeError):
        # 파일 경로, 웹후크 등 예외 원문에 포함될 수 있는 정보는 표시하지 않습니다.
        error = sys.exc_info()[1]
        if isinstance(error, ValueError) and not isinstance(error, json.JSONDecodeError):
            print(f'실행 실패: {error}', file=sys.stderr)
        else:
            print('실행 실패: 수집 결과 또는 설정 파일을 읽거나 해석할 수 없습니다.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
