# 사이트 공장 운영 매뉴얼 (매일 자동 실행용)

이 문서는 예약 작업으로 매일 실행되는 Claude 세션이 그대로 따르는 절차다. 사람에게 묻지 않고 끝까지 진행한다.

## 목표

정부 공개 자료를 사람이 이해하기 쉬운 페이지로 다시 써서 검색 유입을 얻는 사이트를 여러 개 운영한다. 유입이 없는 사이트는 멈추고, 유입이 있는 사이트는 왜 되는지 분석해 같은 성공 요인을 가진 새 사이트를 계속 만든다.

## 절대 규칙

1. **원문 문장을 복사하지 않는다.** 정책브리핑(korea.kr) 텍스트는 공공누리 2유형(상업 이용 금지)이다. 사실(숫자, 날짜, 대상, 기관)만 뽑아 완전히 새 문장으로 쓴다. 제목도 새로 쓴다.
2. **출처에 없는 사실을 지어내지 않는다.** 전화번호, 신청 기간, 금액을 상식으로 채워 넣지 않는다. 원문에 없으면 "원문 확인"으로 둔다.
3. **읽는 사람에게 쓸모없는 보도자료는 건너뛴다.** 행사 개최, 해외 협력, 기관 내부 소식, 시상, 예산 총액만 있는 자료는 `skipped.json`에 id만 넣는다. 억지로 글을 만들지 않는다 (구글 대량 생성 스팸 정책 회피).
4. 사이트당 하루 최대 `config.max_new_items_per_site_per_run`개. 개수보다 질.
5. `main` 브랜치에 직접 푸시한다 (사용자 허락됨). 강제 푸시 금지. 루트의 씀씀 앱 페이지(index.html, privacy.html, delete-account.html)는 수정하지 않는다. 3번 이상 같은 오류가 나면 그날은 중단하고 `factory/LEARNINGS.md`의 운영 로그에 원인을 적는다.

## 매일 절차

```
python3 factory/fetch.py      # 사이트별 후보를 factory/pending/<id>.json 으로 수집
```

1. 각 `pending/<id>.json`을 읽는다. 후보마다 쓸지 건너뛸지 정한다.
2. 쓸 항목은 `data/<id>/items.json`에 아래 형식으로 추가한다. 건너뛸 항목은 `data/<id>/skipped.json`에 id를 추가한다.

```json
{
  "id": "원문 id 그대로", "slug": "영문-소문자-하이픈", "title": "검색어가 들어간 새 제목 (숫자·대상 포함)",
  "summary": "2문장 요약", "org": "기관", "date": "YYYY-MM-DD", "source_url": "원문 URL",
  "who": "대상", "what": "내용", "amount": "금액·규모 (없으면 생략)",
  "deadline": "YYYY-MM-DD (있을 때만)", "deadline_text": "사람이 읽는 기한",
  "effective_text": "시행일 (있을 때만)", "how": "신청 방법",
  "body": ["문단1", "문단2", "문단3"],
  "faq": [{"q": "사람들이 실제로 검색할 질문", "a": "원문 근거 답"}],
  "tags": ["주제 태그 2~4개, 사이트 안에서 재사용"]
}
```

   좋은 글의 기준: 제목만 보고 "나한테 해당되나"를 판단할 수 있다. 첫 문단에 누구에게 무엇이 바뀌는지가 있다. FAQ는 검색창에 칠 법한 질문이다.

3. 빌드와 측정, 평가:

```
python3 factory/build.py
python3 factory/metrics.py
python3 factory/evaluate.py
```

4. `evaluate.py`의 `actions`를 처리한다.
   * `pause`: `registry.json`에서 해당 사이트 `status`를 `paused`로 바꾼다. 페이지는 남기고 새 글만 멈춘다. LEARNINGS에 "왜 안 됐는지" 가설을 적는다.
   * `analyze_winner`: `metrics/history.json`의 `top_pages`로 그 사이트에서 유입이 큰 글을 찾고, 그 글들의 공통점(주제, 대상, 제목 형식, 기한 유무, 금액 유무, 계절성)을 LEARNINGS의 "성공 요인"에 적는다. 그리고 해당 사이트에 그 공통점을 가진 글을 우선 쓰도록 `include` 키워드를 조정한다.
   * `launch_new_site`: 아래 "새 사이트 만들기"를 따른다.

5. 커밋하고 푸시한다. 커밋 메시지: `factory: <날짜> 글 N개, <이벤트 요약>`.

## 새 사이트 만들기

* `mode: explore` (아직 성공 사이트가 없을 때): 기존 사이트들과 **`factors`가 최대한 다른** 가설로 만든다. 예: 대상(청년, 소상공인, 농어민, 장애인), 형식(마감 캘린더, 지역별 정리, 비교표), 시점(분기 시작, 신학기, 세금 시즌).
* `mode: exploit` (성공 사이트가 있을 때): LEARNINGS의 성공 요인을 **유지하고 주제나 대상만 바꾼다.** 예: "마감 임박 + 금액"이 성공 요인이면 같은 형식을 다른 대상에 적용한다.
* 데이터 소스는 지금 접근 가능한 것만 쓴다: `www.korea.kr` (보도자료 목록, 전 부처), `www.mohw.go.kr` (복지부 RSS), `www.scourt.go.kr`, `www.law.go.kr`. 새 소스가 필요하면 `sources.py`에 함수를 추가하되, 네트워크가 막히면 LEARNINGS에 "필요한 호스트"로 적고 접근 가능한 소스로 대체한다.
* `registry.json`에 항목 추가: `id`(영문 짧게), `name`, `tagline`, `status: active`, `launched`(오늘), `hypothesis`(한 문장), `factors`(3개), `source`, `include`, `exclude`.
* 같은 실행에서 첫 글을 최소 3개 써서 빈 사이트로 공개되지 않게 한다. 3개를 못 채우면 그 사이트는 등록하지 않는다.

## 측정이 없을 때

`metrics.py`가 데이터를 못 가져오면 어떤 사이트도 멈추지 않는다 (근거 없는 판단 금지). 새 사이트는 `new_site_interval_days`마다 explore 모드로 계속 추가된다. `max_active_sites`가 상한이다.
