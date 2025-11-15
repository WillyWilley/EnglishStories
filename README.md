# 📺 YouTube 영어 교육 콘텐츠 자동화 프로젝트

## 🎯 프로젝트 개요
하루 1개의 영어 교육 영상을 8개 언어로 자동 제작하여 YouTube에 업로드하는 시스템

## 🚀 시작하기

### 1. 환경 설정
```bash
# 가상환경 생성
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 패키지 설치
pip install -r requirements.txt
```

### 2. API 키 설정
`.env` 파일에 필요한 API 키 입력:
- OpenAI API Key
- YouTube Data API Key

### 3. FFmpeg 설치
```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt update
sudo apt install ffmpeg

# Windows
# ffmpeg.org에서 다운로드 후 PATH 설정
```

## 📁 프로젝트 구조
- `FRONTEND/`: 스크립트 생성
- `NO_SUB_VIDEO/`: 자막 없는 영상 제작
- `WITH_SUB_VIDEO/`: 자막 있는 영상 제작  
- `LANGUAGE_FINALS/`: 언어별 최종본 제작 및 업로드

## 🎬 실행 방법

### 전체 파이프라인 실행
```bash
python main.py --mode full
```

### 개별 모듈 실행
```bash
# 스크립트만 생성
python main.py --mode frontend

# 영상만 제작
python main.py --mode production

# 업로드만 실행
python main.py --mode upload
```

## 📊 워크플로우
1. **Frontend**: GPT로 영어 대화 스크립트 생성
2. **User Input**: 5개 씬 이미지 준비
3. **No-Sub Video**: TTS + 이미지로 자막 없는 영상 제작
4. **With-Sub Video**: Whisper로 자막 생성 후 합성
5. **Language Finals**: 8개 언어별 최종본 제작
6. **Upload**: YouTube 자동 업로드

## 🔧 주요 기능
- ✅ 일일 1개 영상 자동 생산
- ✅ 8개 언어 지원
- ✅ 6명 캐릭터 음성 (OpenAI TTS)
- ✅ Whisper 자막 자동 생성
- ✅ YouTube 자동 업로드

## 📝 라이선스
MIT License

## 👥 기여
Issues와 Pull Requests 환영합니다!
