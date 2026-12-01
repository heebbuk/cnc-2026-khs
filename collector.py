"""한국어 위키백과의 2026 한국시리즈 결과를 수집합니다."""
import json
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent
URL = 'https://ko.wikipedia.org/wiki/2026%EB%85%84_%ED%95%9C%EA%B5%AD%EC%8B%9C%EB%A6%AC%EC%A6%88'
AGENT = 'cnc-collector/1.0 (https://github.com/heebbuk/cnc-2026-khs)'
CACHE = ROOT / '.cache'


def fetch(url, path):
    # 한 번 받은 응답은 재실행 시 다시 요청하지 않습니다.
    if path.exists():
        return path.read_bytes()
    for attempt in range(2):
        try:
            with urlopen(Request(url, headers={'User-Agent': AGENT}), timeout=30) as response:
                data = response.read()
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
            return data
        except HTTPError as error:
            if error.code != 429 or attempt or not error.headers.get('Retry-After'):
                raise
            retry = error.headers['Retry-After']
            delay = int(retry) if retry.isdigit() else max(0, (parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds())
            time.sleep(delay)


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = False
        self.heading_text = []
        self.section = False
        self.depth = 0
        self.finished = False
        self.cell = None
        self.row = []
        self.rows = []
        self.spans = {}

    def handle_starttag(self, tag, attrs):
        if tag in ('h1', 'h2', 'h3'):
            self.heading = True
            self.heading_text = []
        if self.section and not self.finished and tag == 'table':
            self.depth += 1
        if self.depth == 1 and tag == 'tr':
            self.row = []
        if self.depth == 1 and tag in ('td', 'th'):
            attrs = dict(attrs)
            self.cell = {'text': [], 'rowspan': int(attrs.get('rowspan', '1')), 'colspan': int(attrs.get('colspan', '1'))}

    def handle_data(self, data):
        if self.heading:
            self.heading_text.append(data)
        if self.cell is not None:
            self.cell['text'].append(data)

    def handle_endtag(self, tag):
        if tag in ('h1', 'h2', 'h3') and self.heading:
            self.section = ''.join(self.heading_text).strip() == '경기 기록'
            self.heading = False
        if self.depth == 1 and tag in ('td', 'th') and self.cell is not None:
            cell = self.cell
            self.row.append((' '.join(''.join(cell['text']).split()), cell['rowspan'], cell['colspan']))
            self.cell = None
        if self.depth == 1 and tag == 'tr' and self.row:
            # rowspan과 colspan을 실제 열 위치에 펼칩니다.
            values, col = [], 0
            cells = iter(self.row)
            while True:
                if col in self.spans:
                    value, remaining = self.spans[col]
                    values.append(value)
                    if remaining == 1:
                        del self.spans[col]
                    else:
                        self.spans[col] = (value, remaining - 1)
                    col += 1
                    continue
                try:
                    value, rowspan, colspan = next(cells)
                except StopIteration:
                    break
                for _ in range(colspan):
                    values.append(value)
                    if rowspan > 1:
                        self.spans[col] = (value, rowspan - 1)
                    col += 1
            self.rows.append(values)
        if tag == 'table' and self.depth:
            self.depth -= 1
            if not self.depth:
                self.finished = True


def collect(html):
    parser = TableParser()
    parser.feed(html)
    if not parser.rows or parser.rows[0][:6] != ['일시', '경기', '원정팀(선공)', '스코어', '홈팀(후공)', '개최 구장']:
        raise ValueError('경기 기록 요약 표 또는 예상한 열을 찾지 못했습니다.')
    items = []
    for row in parser.rows[1:]:
        if len(row) < 6 or not re.fullmatch(r'[1-5]차전', row[1]):
            continue
        day, game, away, score, home, stadium = row[:6]
        date = re.search(r'(\d{1,2})월\s*(\d{1,2})일', day)
        points = re.fullmatch(r'(\d+)\s*[-–:]\s*(\d+)', score)
        if not date or not points or not all((away, home, stadium)):
            raise ValueError(f'{game}의 필수 항목을 읽을 수 없습니다: {row}')
        date_kst = datetime(2026, int(date[1]), int(date[2])).strftime('%Y-%m-%d')
        a, b = map(int, points.groups())
        winner = '무승부' if a == b else (away if a > b else home) + ' 승리'
        items.append({'title': f'{away} {a} : {b} {home}', 'detail': f'{date_kst} · 2026 한국시리즈 {game} · {winner} · {stadium}', 'url': f'{URL}#{game}', 'date_kst': date_kst})
    if len(items) != 5 or len({item['url'] for item in items}) != 5:
        raise ValueError(f'서로 다른 1~5차전 결과가 필요하지만 {len(items)}건을 찾았습니다.')
    return sorted(items, key=lambda item: item['date_kst'], reverse=True)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    # HTML 캐시가 없을 때만 robots.txt를 확인한 다음 문서를 요청합니다.
    if not (CACHE / 'kbo.html').exists():
        robots = fetch('https://ko.wikipedia.org/robots.txt', CACHE / 'robots.txt').decode('utf-8-sig')
        parser = RobotFileParser()
        parser.parse(robots.splitlines())
        if not parser.can_fetch(AGENT, URL):
            raise ValueError('robots.txt가 문서 접근을 허용하지 않습니다.')
    html = fetch(URL, CACHE / 'kbo.html').decode('utf-8')
    result = {'source_id': 'kbo', 'title': 'KBO 한국시리즈 경기 결과', 'source_name': '한국어 위키백과', 'source_url': URL, 'license': 'CC BY-SA 4.0', 'collected_at': datetime.fromtimestamp((CACHE / 'kbo.html').stat().st_mtime, timezone.utc).isoformat(), 'items': collect(html)}
    output = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    (ROOT / 'collected.json').write_text(output, encoding='utf-8')
    print(output, end='')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        print(f'수집 실패: {error}', file=sys.stderr)
        sys.exit(1)
