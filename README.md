# Studio Bomi — App Portal (`studiobomi.github.io`)

Studio Bomi의 4개국어(한국어 · English · 日本語 · Español) SEO 앱 포털입니다.
`data/` 의 데이터만 고치고 `python3 build.py` 를 실행하면 메인·목록·카테고리·앱 상세·관련 앱·`sitemap.xml`·검색 인덱스가 전부 다시 생성됩니다.

## 구조

```
build.py                 데이터 기반 정적 사이트 생성기 (Python 3 표준 라이브러리만 사용)
data/site.json           브랜드·카테고리·UI 문구(4개국어)·홈/소개/문의/방침/약관 콘텐츠
data/apps/<slug>.json    앱 1개 = 파일 1개 (19개). 모든 언어 콘텐츠·SEO·스크린샷 경로 포함
assets/css/style.css     디자인 (크림/스카이 톤, 모바일 우선 반응형)
assets/js/app.js         최소 JS: GA4 이벤트 슬롯(sbTrack)·클릭 추적·앱 검색/필터
assets/apps/             앱 아이콘 (PNG)
assets/og/               Open Graph 이미지 1200×630 (홈 4개 언어 + 앱별 × 4개 언어)
assets/shots/<slug>/<loc>/01~04.webp   Google Play 스크린샷 (WebP 560px)
assets/search-index.json 검색 인덱스 (빌드 시 자동 생성)
app-ads.txt, version.json, *-privacy.html   기존 TripleHome에서 복사 (앱 인앱 업데이트·AdMob·방침 URL 유지)
index.html, apps/, apps/<slug>/, category/<slug>/, categories/, about/, contact/,
privacy-policy/, terms/, search/ (+ en/ ja/ es/), 404.html, robots.txt, sitemap.xml
```

## 앱 추가하기 (1줄)

```bash
# 1) data/apps/<slug>.json 을 하나 복사해 내용을 바꾸고
# 2) 빌드 + 자동 검증(제목/설명 중복·hreflang·JSON-LD·깨진 링크·이미지 alt 검사)
python3 build.py --check
# 3) 커밋 & 푸시 → GitHub Pages 자동 반영
git add -A && git commit -m "feat: add <slug>" && git push
```

`data/apps/<slug>.json` 주요 필드:

| 필드 | 설명 |
| --- | --- |
| `slug`, `package`, `playUrl`, `privacy` | 앱 식별자·스토어·방침 |
| `status` | `live`(출시 완료) 또는 `review`(심사 중) |
| `categories` | `faith` · `learning` · `games` · `pets` · `productivity` · `daily` |
| `popular` / `recommended` / `featured` | 홈의 인기·추천·스포트라이트 노출 |
| `related` | 관련 앱 추천 슬러그 4개 |
| `releaseDate`, `version`, `updatedAt` | 등록일·버전·업데이트일 |
| `i18n.{ko,en,ja,es}` | 이름·한 줄 소개(`tagline`)·`short`·`lead`·`chips`·`problem`·`forWhom`·`features`·`tips`·`diffs`·`faqs`·`seoTitle`·`seoDesc`·`keywords` |

## SEO

- 4개국어 라우트: `/`(ko) · `/en/` · `/ja/` · `/es/` — 모든 페이지에 `hreflang="ko|en|ja|es|x-default"` 상호 연결
- 페이지별 고유 `title` · `description` · `canonical` · OG · Twitter Card · 단일 `H1`
- JSON-LD: 홈 `Organization`+`WebSite`+`CollectionPage`+`FAQPage`, 앱 상세 `SoftwareApplication`+`FAQPage`+`BreadcrumbList`, 목록/카테고리 `CollectionPage`+`ItemList`+`BreadcrumbList`
- `sitemap.xml` (147 URL, `xhtml:link` 다국어 대체 포함, 중복 0) · `robots.txt` · `404.html`
- 검색 결과 페이지 `/search/` 및 각 언어 `/en|ja|es/search/` 는 `noindex, follow`
- 301 리다이렉트는 사용하지 않음 (모든 페이지가 실제 정적 파일)

## GA4 연결

`assets/js/app.js` 상단의 `GA4_MEASUREMENT_ID` 에 측정 ID(`G-XXXXXXX`)를 넣으면 GA4가 로드되고
아래 이벤트가 전송됩니다. 비어 있으면 외부 요청 없이 `dataLayer` 와 콘솔(`[sbTrack]`)에만 기록됩니다.

`app_detail_view` · `app_download_click` · `related_app_click` · `category_click` · `app_search` (+ `app_click`)

## 검증

```bash
python3 build.py --check
```

빌드한 전체 HTML(152개)에 대해 제목/설명/캐노니컬 중복, hreflang 5종, JSON-LD 파싱, `H1` 1개,
이미지 `alt`·`loading`, 내부 링크/에셋 존재, 사이트맵 URL 일치를 검사합니다.
