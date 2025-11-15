#!/usr/bin/env python3
"""
YouTube 영어 교육 콘텐츠 자동화 프로젝트 폴더 구조 생성 스크립트
실행: python create_project_structure.py
"""

import os
import json
import yaml
from pathlib import Path
from datetime import datetime

def create_directory(path):
    """디렉토리 생성"""
    Path(path).mkdir(parents=True, exist_ok=True)
    print(f"📁 Created: {path}")

def create_file(path, content=""):
    """파일 생성"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"📄 Created: {path}")

def create_project_structure():
    """전체 프로젝트 구조 생성"""
    
    print("🚀 YouTube 영어 교육 콘텐츠 자동화 프로젝트 구조 생성 시작...")
    print("=" * 60)
    
    # 1. 메인 디렉토리 구조
    directories = [
        # Frontend
        "FRONTEND",
        "FRONTEND/core",
        "FRONTEND/generators",
        
        # No Sub Video
        "NO_SUB_VIDEO",
        
        # With Sub Video
        "WITH_SUB_VIDEO",
        
        # Language Finals
        "LANGUAGE_FINALS",
        
        # Config
        "config",
        
        # Assets
        "assets/intro",
        "assets/fonts",
        "assets/characters",
        
        # Data (샘플 세션 폴더)
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/shared",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/shared/images",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/shared/audio",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/shared/english_lesson",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/ko",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/en",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/ja",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/zh",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/hi",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/vi",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/es",
        f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session/languages/pt",
        
        # Logs
        "logs",
    ]
    
    for directory in directories:
        create_directory(directory)
    
    # 2. Config 파일들
    config_files = {
        "config/languages.yaml": """# 8개 언어 설정
languages:
  ko:
    name: "한국어"
    code: "ko"
    youtube_title_suffix: "영어 회화 레슨"
    font: "NotoSansKR.ttf"
    
  en:
    name: "English"
    code: "en"
    youtube_title_suffix: "English Conversation Lesson"
    font: "Arial.ttf"
    
  ja:
    name: "日本語"
    code: "ja"
    youtube_title_suffix: "英会話レッスン"
    font: "NotoSansJP.ttf"
    
  zh:
    name: "中文"
    code: "zh"
    youtube_title_suffix: "英语会话课"
    font: "NotoSansSC.ttf"
    
  hi:
    name: "हिन्दी"
    code: "hi"
    youtube_title_suffix: "अंग्रेजी वार्तालाप पाठ"
    font: "NotoSansDevanagari.ttf"
    
  vi:
    name: "Tiếng Việt"
    code: "vi"
    youtube_title_suffix: "Bài học hội thoại tiếng Anh"
    font: "NotoSansVI.ttf"
    
  es:
    name: "Español"
    code: "es"
    youtube_title_suffix: "Lección de conversación en inglés"
    font: "NotoSansES.ttf"
    
  pt:
    name: "Português"
    code: "pt"
    youtube_title_suffix: "Aula de conversação em inglês"
    font: "NotoSansPT.ttf"
""",

        "config/characters.yaml": """# 6명 캐릭터 설정
characters:
  willy:
    name: "Willy"
    gender: "male"
    voice: "alloy"  # OpenAI TTS voice
    image: "willy.png"
    color: "#4A90E2"  # 자막 색상
    
  lia:
    name: "Lia"
    gender: "female"
    voice: "nova"
    image: "lia.png"
    color: "#E94B8C"
    
  eric:
    name: "Eric"
    gender: "male"
    voice: "onyx"
    image: "eric.png"
    color: "#50C878"
    
  john:
    name: "John"
    gender: "male"
    voice: "echo"
    image: "john.png"
    color: "#FFB347"
    
  olivia:
    name: "Olivia"
    gender: "female"
    voice: "shimmer"
    image: "olivia.png"
    color: "#9B59B6"
    
  noah:
    name: "Noah"
    gender: "male"
    voice: "fable"
    image: "noah.png"
    color: "#3498DB"
""",

        "config/topics.yaml": """# 주제 리스트
topics:
  daily_life:
    - greetings
    - weather
    - family
    - hobbies
    - food_ordering
    - shopping
    - directions
    - time_date
    
  travel:
    - airport
    - hotel
    - transportation
    - sightseeing
    - restaurant
    - emergency
    
  business:
    - meeting
    - presentation
    - phone_calls
    - email
    - negotiation
    - networking
    
  social:
    - party
    - sports
    - movies
    - music
    - books
    - social_media

used_topics: []  # 사용된 주제 기록
"""
    }
    
    for filepath, content in config_files.items():
        create_file(filepath, content)
    
    # 3. Python 파일들 (기본 템플릿)
    python_files = {
        # FRONTEND
        "FRONTEND/__init__.py": "",
        "FRONTEND/core/__init__.py": "",
        "FRONTEND/generators/__init__.py": "",
        
        "FRONTEND/core/config_manager.py": '''"""설정 파일 관리 모듈"""
import yaml
from pathlib import Path

class ConfigManager:
    def __init__(self):
        self.config_dir = Path("config")
        self.languages = self.load_yaml("languages.yaml")
        self.characters = self.load_yaml("characters.yaml")
        self.topics = self.load_yaml("topics.yaml")
    
    def load_yaml(self, filename):
        with open(self.config_dir / filename, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
''',

        "FRONTEND/core/topic_selector.py": '''"""주제 선택 모듈"""
import random
import yaml

class TopicSelector:
    def __init__(self, config_manager):
        self.config = config_manager
        
    def select_topic(self):
        """중복 방지하여 주제 선택"""
        # TODO: 구현
        pass
''',

        "FRONTEND/generators/script_generator.py": '''"""GPT를 이용한 스크립트 생성"""
import openai
import json

class ScriptGenerator:
    def __init__(self, api_key):
        self.client = openai.OpenAI(api_key=api_key)
        
    def generate_dialogue(self, topic, characters):
        """영어 대화문 생성"""
        # TODO: GPT API 호출 구현
        pass
''',

        "FRONTEND/main.py": '''"""Frontend 메인 실행 파일"""
from core.config_manager import ConfigManager
from core.topic_selector import TopicSelector
from generators.script_generator import ScriptGenerator

def main():
    print("🎬 Frontend: 스크립트 생성 시작...")
    # TODO: 구현

if __name__ == "__main__":
    main()
''',

        # NO_SUB_VIDEO
        "NO_SUB_VIDEO/__init__.py": "",
        
        "NO_SUB_VIDEO/tts_generator.py": '''"""OpenAI TTS 음성 생성"""
import openai
from pathlib import Path

class TTSGenerator:
    def __init__(self, api_key):
        self.client = openai.OpenAI(api_key=api_key)
        
    def generate_voice(self, text, voice, output_path):
        """텍스트를 음성으로 변환"""
        # TODO: OpenAI TTS API 구현
        pass
''',

        "NO_SUB_VIDEO/image_processor.py": '''"""이미지 전처리"""
from PIL import Image
import numpy as np

class ImageProcessor:
    def __init__(self):
        pass
        
    def process_scene_image(self, image_path):
        """씬 이미지 처리"""
        # TODO: 구현
        pass
''',

        "NO_SUB_VIDEO/video_creator.py": '''"""FFmpeg를 이용한 영상 생성"""
import subprocess
import os

class VideoCreator:
    def __init__(self):
        pass
        
    def create_video(self, images, audio, output_path):
        """이미지와 오디오로 영상 생성"""
        # TODO: FFmpeg 명령어 구현
        pass
''',

        "NO_SUB_VIDEO/main.py": '''"""자막 없는 영상 제작 메인"""
from tts_generator import TTSGenerator
from image_processor import ImageProcessor
from video_creator import VideoCreator

def main():
    print("🎥 자막 없는 영상 제작 시작...")
    # TODO: 구현

if __name__ == "__main__":
    main()
''',

        # WITH_SUB_VIDEO
        "WITH_SUB_VIDEO/__init__.py": "",
        
        "WITH_SUB_VIDEO/whisper_subtitle.py": '''"""Whisper를 이용한 자막 생성"""
import whisper
import json

class WhisperSubtitle:
    def __init__(self):
        self.model = whisper.load_model("base")
        
    def generate_subtitle(self, audio_path):
        """오디오에서 자막 추출"""
        # TODO: Whisper 구현
        pass
''',

        "WITH_SUB_VIDEO/subtitle_overlay.py": '''"""FFmpeg를 이용한 자막 합성"""
import subprocess

class SubtitleOverlay:
    def __init__(self):
        pass
        
    def overlay_subtitle(self, video_path, subtitle_path, output_path):
        """영상에 자막 합성"""
        # TODO: FFmpeg 자막 합성 구현
        pass
''',

        "WITH_SUB_VIDEO/main.py": '''"""자막 있는 영상 제작 메인"""
from whisper_subtitle import WhisperSubtitle
from subtitle_overlay import SubtitleOverlay

def main():
    print("📝 자막 있는 영상 제작 시작...")
    # TODO: 구현

if __name__ == "__main__":
    main()
''',

        # LANGUAGE_FINALS
        "LANGUAGE_FINALS/__init__.py": "",
        
        "LANGUAGE_FINALS/video_merger.py": '''"""FFmpeg를 이용한 영상 결합"""
import subprocess

class VideoMerger:
    def __init__(self):
        pass
        
    def merge_videos(self, intro_path, lesson_with_sub, lesson_no_sub, output_path):
        """인트로 + 자막있는 영상 + 자막없는 영상 결합"""
        # TODO: FFmpeg concat 구현
        pass
''',

        "LANGUAGE_FINALS/uploader.py": '''"""YouTube 업로드"""
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

class YouTubeUploader:
    def __init__(self, credentials):
        self.youtube = build('youtube', 'v3', credentials=credentials)
        
    def upload_video(self, video_path, title, description, tags):
        """YouTube에 영상 업로드"""
        # TODO: YouTube API 구현
        pass
''',

        "LANGUAGE_FINALS/main.py": '''"""언어별 최종본 제작 및 업로드 메인"""
from video_merger import VideoMerger
from uploader import YouTubeUploader

def main():
    print("🌍 언어별 최종본 제작 및 업로드 시작...")
    # TODO: 구현

if __name__ == "__main__":
    main()
''',

        # 메인 파이프라인
        "main.py": '''#!/usr/bin/env python3
"""
YouTube 영어 교육 콘텐츠 자동화 메인 파이프라인
전체 프로세스 통합 실행
"""

import os
import sys
import argparse
from datetime import datetime
from pathlib import Path

def run_pipeline(mode="full"):
    """
    파이프라인 실행
    mode: 'full' (전체), 'frontend' (스크립트만), 'production' (영상제작만), 'upload' (업로드만)
    """
    print("=" * 60)
    print("🎬 YouTube 영어 교육 콘텐츠 자동화 시스템")
    print(f"📅 실행 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📌 실행 모드: {mode}")
    print("=" * 60)
    
    if mode in ["full", "frontend"]:
        print("\\n[1/4] Frontend - 스크립트 생성")
        os.system("python FRONTEND/main.py")
        
    if mode in ["full", "production"]:
        print("\\n[2/4] 자막 없는 영상 제작")
        os.system("python NO_SUB_VIDEO/main.py")
        
        print("\\n[3/4] 자막 있는 영상 제작")
        os.system("python WITH_SUB_VIDEO/main.py")
        
    if mode in ["full", "upload"]:
        print("\\n[4/4] 언어별 최종본 제작 및 업로드")
        os.system("python LANGUAGE_FINALS/main.py")
    
    print("\\n✅ 파이프라인 실행 완료!")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YouTube 영어 교육 콘텐츠 자동화")
    parser.add_argument(
        "--mode",
        type=str,
        default="full",
        choices=["full", "frontend", "production", "upload"],
        help="실행 모드 선택"
    )
    
    args = parser.parse_args()
    run_pipeline(args.mode)
''',

        # 환경 설정 파일들
        ".env": """# API Keys
OPENAI_API_KEY=your_openai_api_key_here
YOUTUBE_API_KEY=your_youtube_api_key_here

# Paths
PROJECT_ROOT=/path/to/english-learning-videos
FFMPEG_PATH=/usr/local/bin/ffmpeg

# Settings
DEBUG=False
LOG_LEVEL=INFO
""",

        ".gitignore": """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
.venv

# Environment
.env
.env.local

# Data
data/
!data/.gitkeep

# Logs
logs/
*.log

# Assets (large files)
assets/intro/*.mp4
assets/fonts/*.ttf
assets/characters/*.png

# OS
.DS_Store
Thumbs.db

# IDE
.vscode/
.idea/
*.swp
*.swo

# YouTube credentials
client_secrets.json
credentials.json
token.pickle
""",

        "requirements.txt": """# Core dependencies
python-dotenv==1.0.0
pyyaml==6.0.1

# OpenAI
openai==1.12.0
whisper==1.1.10

# Image/Video processing
Pillow==10.2.0
opencv-python==4.9.0.80
moviepy==1.0.3
ffmpeg-python==0.2.0

# YouTube API
google-api-python-client==2.117.0
google-auth==2.27.0
google-auth-oauthlib==1.2.0
google-auth-httplib2==0.2.0

# Audio processing
pydub==0.25.1
librosa==0.10.1
soundfile==0.12.1

# Utilities
numpy==1.26.3
pandas==2.2.0
tqdm==4.66.1
colorama==0.4.6

# Logging
loguru==0.7.2
""",

        "README.md": """# 📺 YouTube 영어 교육 콘텐츠 자동화 프로젝트

## 🎯 프로젝트 개요
하루 1개의 영어 교육 영상을 8개 언어로 자동 제작하여 YouTube에 업로드하는 시스템

## 🚀 시작하기

### 1. 환경 설정
```bash
# 가상환경 생성
python -m venv venv
source venv/bin/activate  # Windows: venv\\Scripts\\activate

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
"""
    }
    
    for filepath, content in python_files.items():
        create_file(filepath, content)
    
    # 4. 빈 파일들 생성 (placeholder)
    placeholder_files = [
        # 로그 파일
        "logs/.gitkeep",
        "data/.gitkeep",
        
        # 에셋 placeholder
        "assets/intro/.gitkeep",
        "assets/fonts/.gitkeep", 
        "assets/characters/.gitkeep",
    ]
    
    for filepath in placeholder_files:
        create_file(filepath, "")
    
    # 5. 샘플 데이터 생성
    sample_script = {
        "topic": "greetings",
        "duration": "5:00",
        "scenes": [
            {
                "scene_number": 1,
                "description": "Morning greeting at coffee shop",
                "dialogues": [
                    {"character": "Willy", "text": "Good morning! How are you today?"},
                    {"character": "Lia", "text": "I'm doing great, thanks! How about you?"}
                ]
            }
        ]
    }
    
    sample_dir = f"data/sample_{datetime.now().strftime('%Y%m%d')}_greetings_session"
    create_file(
        f"{sample_dir}/shared/script.json",
        json.dumps(sample_script, indent=2, ensure_ascii=False)
    )
    
    print("\n" + "=" * 60)
    print("✅ 프로젝트 구조 생성 완료!")
    print("=" * 60)
    print("\n📌 다음 단계:")
    print("1. .env 파일에 API 키 입력")
    print("2. FFmpeg 설치 확인")
    print("3. pip install -r requirements.txt 실행")
    print("4. assets 폴더에 필요한 리소스 추가:")
    print("   - intro/*.mp4 (언어별 인트로 영상)")
    print("   - fonts/*.ttf (언어별 폰트)")
    print("   - characters/*.png (캐릭터 이미지)")
    print("\n🚀 준비가 완료되면: python main.py --mode full")

if __name__ == "__main__":
    create_project_structure()