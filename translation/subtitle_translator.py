#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GPT-4를 사용한 자막 번역
영어 자막(final_en.srt)을 각 언어로 번역
"""

import os
from pathlib import Path
import logging

# .env 파일 로드
try:
    from dotenv import load_dotenv
    # work4 폴더의 .env 파일 로드
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)
    print(f"✅ .env 파일 로드: {env_path}")
except ImportError:
    print("Warning: dotenv not installed. Using environment variables only.")

# OpenAI import
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    print("❌ OpenAI package not installed")
    OPENAI_AVAILABLE = False

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


# 언어별 설정
LANGUAGE_CONFIG = {
    'ko': {
        'name': '한국어',
        'system_prompt': '당신은 영어를 자연스러운 한국어로 번역하는 전문 번역가입니다. 영어 학습 콘텐츠이므로 이해하기 쉽게 번역하세요.'
    },
    'ja': {
        'name': '日本語',
        'system_prompt': 'あなたは英語を自然な日本語に翻訳する専門翻訳者です。英語学習コンテンツなので分かりやすく翻訳してください。'
    },
    'zh': {
        'name': '简体中文',
        'system_prompt': '您是专业的英语到简体中文翻译专家。这是英语学习内容,请翻译得通俗易懂。'
    },
    'es': {
        'name': 'Español',
        'system_prompt': 'Eres un traductor profesional que traduce inglés a español natural. Este es contenido de aprendizaje de inglés, así que traduce de manera clara.'
    },
    'pt': {
        'name': 'Português',
        'system_prompt': 'Você é um traductor profissional que traduz inglês para português natural. Este é conteúdo de aprendizagem de inglês, então traduza de forma clara.'
    },
    'hi': {
        'name': 'हिन्दी',
        'system_prompt': 'आप एक पेशेवर अनुवादक हैं जो अंग्रेजी को प्राकृतिक हिंदी में अनुवाद करते हैं। यह अंग्रेजी सीखने की सामग्री है, इसलिए समझने में आसान तरीके से अनुवाद करें।'
    },
    'vi': {
        'name': 'Tiếng Việt',
        'system_prompt': 'Bạn là một dịch giả chuyên nghiệp dịch tiếng Anh sang tiếng Việt tự nhiên. Đây là nội dung học tiếng Anh, vì vậy hãy dịch một cách dễ hiểu.'
    },
    'id': {
        'name': 'Bahasa Indonesia',
        'system_prompt': 'Anda adalah penerjemah profesional yang menerjemahkan bahasa Inggris ke bahasa Indonesia yang alami. Ini adalah konten pembelajaran bahasa Inggris, jadi terjemahkan dengan jelas.'
    },
    'ar': {
        'name': 'العربية',
        'system_prompt': 'أنت مترجم محترف تترجم من الإنجليزية إلى العربية الطبيعية. هذا محتوى تعليمي للغة الإنجليزية، لذا قم بالترجمة بطريقة واضحة.'
    }
}


class SubtitleTranslator:
    """자막 번역기 - GPT-4로 다국어 번역"""
    
    def __init__(self, session_path: str):
        """
        초기화
        
        Args:
            session_path: 세션 폴더 경로 (예: data/World_attraction_3)
        """
        self.session_path = Path(session_path)
        self.subtitles_dir = self.session_path / "subtitles"
        self.english_srt = self.subtitles_dir / "final_en.srt"
        
        # 영어 자막 파일 확인
        if not self.english_srt.exists():
            raise FileNotFoundError(
                f"영어 자막 파일이 없습니다: {self.english_srt}\n"
                f"먼저 subtitle_generator.py를 실행하세요."
            )
        
        # OpenAI 클라이언트 설정
        self.client = None
        if OPENAI_AVAILABLE:
            api_key = os.getenv('OPENAI_API_KEY')
            if api_key:
                self.client = OpenAI(api_key=api_key)
                logger.info("✅ OpenAI API 사용 가능")
            else:
                logger.error("❌ OPENAI_API_KEY가 .env 파일에 없습니다")
                raise ValueError("OPENAI_API_KEY required")
        else:
            raise ImportError("OpenAI package required")
        
        logger.info(f"\n{'='*60}")
        logger.info(f"Subtitle Translator 초기화")
        logger.info(f"{'='*60}")
        logger.info(f"세션: {self.session_path.name}")
        logger.info(f"영어 자막: {self.english_srt.name}")
        logger.info(f"출력: {self.subtitles_dir}")
    
    def load_srt(self, srt_path: Path) -> list:
        """SRT 파일 로드"""
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # SRT 파싱
        subtitles = []
        blocks = content.strip().split('\n\n')
        
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) >= 3:
                index = lines[0]
                timestamp = lines[1]
                text = '\n'.join(lines[2:])
                
                subtitles.append({
                    'index': index,
                    'timestamp': timestamp,
                    'text': text
                })
        
        return subtitles
    
    def translate_text(self, text: str, target_language: str) -> str:
        """GPT-4로 텍스트 번역"""
        lang_config = LANGUAGE_CONFIG[target_language]
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": lang_config['system_prompt']},
                    {"role": "user", "content": f"다음 영어 자막을 {lang_config['name']}로 번역하세요. 번역문만 출력하세요:\n\n{text}"}
                ],
                temperature=0.3,
                max_tokens=500
            )
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            logger.error(f"번역 실패: {e}")
            return text  # 실패 시 원문 반환
    
    def save_srt(self, subtitles: list, output_path: Path):
        """SRT 파일로 저장"""
        with open(output_path, 'w', encoding='utf-8') as f:
            for sub in subtitles:
                f.write(f"{sub['index']}\n")
                f.write(f"{sub['timestamp']}\n")
                f.write(f"{sub['text']}\n\n")
    
    def translate_to_language(self, target_language: str, force: bool = False) -> bool:
        """특정 언어로 번역"""
        if target_language not in LANGUAGE_CONFIG:
            logger.error(f"지원하지 않는 언어: {target_language}")
            return False
        
        lang_config = LANGUAGE_CONFIG[target_language]
        output_file = self.subtitles_dir / f"final_{target_language}.srt"
        
        # 기존 파일 확인
        if output_file.exists() and not force:
            logger.info(f"\n기존 {lang_config['name']} 자막 발견: {output_file.name}")
            response = input("다시 번역하시겠습니까? (y/N): ").strip().lower()
            if response != 'y':
                logger.info("기존 자막을 사용합니다.")
                return True
        
        logger.info(f"\n{'='*60}")
        logger.info(f"{lang_config['name']} 번역 시작")
        logger.info(f"{'='*60}")
        
        # 1. 영어 자막 로드
        english_subtitles = self.load_srt(self.english_srt)
        total = len(english_subtitles)
        logger.info(f"자막 세그먼트 수: {total}개\n")
        
        # 2. 각 자막 번역
        translated_subtitles = []
        
        for i, sub in enumerate(english_subtitles, 1):
            # 진행률 표시
            print(f"[{i}/{total}] 번역 중... ", end='', flush=True)
            
            # 번역
            translated_text = self.translate_text(sub['text'], target_language)
            
            translated_subtitles.append({
                'index': sub['index'],
                'timestamp': sub['timestamp'],
                'text': translated_text
            })
            
            # 번역 결과 표시 (처음 30자만)
            print(f"✅ {translated_text[:30]}...")
        
        # 3. 파일 저장
        self.save_srt(translated_subtitles, output_file)
        
        logger.info(f"\n✅ {lang_config['name']} 자막 저장: {output_file.name}")
        return True
    
    def translate_all(self, languages: list = None, force: bool = False) -> dict:
        """모든 언어로 번역"""
        if languages is None:
            languages = list(LANGUAGE_CONFIG.keys())
        
        logger.info(f"\n{'='*60}")
        logger.info(f"다국어 자막 번역 시작")
        logger.info(f"{'='*60}")
        logger.info(f"번역 언어: {', '.join([LANGUAGE_CONFIG[lang]['name'] for lang in languages])}")
        
        results = {}
        
        for lang in languages:
            success = self.translate_to_language(lang, force=force)
            results[lang] = success
        
        # 최종 요약
        logger.info(f"\n{'='*60}")
        logger.info(f"번역 완료!")
        logger.info(f"{'='*60}")
        logger.info(f"출력 폴더: {self.subtitles_dir}")
        logger.info(f"\n생성된 파일:")
        
        for lang in languages:
            output_file = self.subtitles_dir / f"final_{lang}.srt"
            if output_file.exists():
                size = output_file.stat().st_size / 1024
                logger.info(f"  ✅ {output_file.name} ({size:.1f} KB)")
        
        return results


def find_latest_project():
    """data 폴더에서 가장 최근 프로젝트 찾기"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        return None
    
    # final.mp4와 final_en.srt가 있는 프로젝트만
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            video_file = folder / "video" / "final.mp4"
            subtitle_file = folder / "subtitles" / "final_en.srt"
            if video_file.exists() and subtitle_file.exists():
                projects.append(folder)
    
    if not projects:
        return None
    
    # 가장 최근 수정된 프로젝트
    projects.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return projects[0]


def select_project_interactive():
    """대화형 프로젝트 선택"""
    data_dir = Path("data")
    
    if not data_dir.exists():
        print("❌ data 폴더가 없습니다")
        return None
    
    # 유효한 프로젝트 찾기
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            video_file = folder / "video" / "final.mp4"
            subtitle_file = folder / "subtitles" / "final_en.srt"
            if video_file.exists() and subtitle_file.exists():
                projects.append(folder)
    
    if not projects:
        print("❌ 유효한 프로젝트가 없습니다 (final.mp4와 final_en.srt 필요)")
        return None
    
    if len(projects) == 1:
        print(f"✅ 프로젝트 자동 선택: {projects[0].name}")
        return projects[0]
    
    # 여러 프로젝트가 있으면 선택
    print("\n📁 사용 가능한 프로젝트:")
    for i, proj in enumerate(projects, 1):
        print(f"  {i}. {proj.name}")
    
    while True:
        try:
            choice = input(f"\n프로젝트 선택 (1-{len(projects)}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                return projects[idx]
            else:
                print("잘못된 번호입니다")
        except (ValueError, KeyboardInterrupt):
            return None


def main():
    """메인 실행 함수"""
    import sys
    
    # session_path 결정
    if len(sys.argv) >= 2:
        # 커맨드라인 인자로 지정
        session_path = Path(sys.argv[1])
    else:
        # 대화형 선택
        session_path = select_project_interactive()
        if not session_path:
            print("\n프로젝트가 선택되지 않았습니다")
            sys.exit(0)
    
    try:
        translator = SubtitleTranslator(session_path)
        
        # 특정 언어 지정 여부
        if len(sys.argv) > 2:
            languages = [lang.strip() for lang in sys.argv[2].split(',')]
            # 유효성 검사
            for lang in languages:
                if lang not in LANGUAGE_CONFIG:
                    logger.error(f"지원하지 않는 언어: {lang}")
                    sys.exit(1)
        else:
            # 모든 언어 자동 번역
            languages = None
            logger.info(f"\n💡 모든 언어로 자동 번역합니다")
        
        # 번역 실행
        results = translator.translate_all(languages)
        
        # 결과 확인
        if all(results.values()):
            print("\n✅ 모든 번역 완료!")
            sys.exit(0)
        else:
            print("\n⚠️  일부 번역 실패")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n❌ 오류: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()