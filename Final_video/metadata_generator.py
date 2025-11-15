"""
메타데이터 생성 모듈 (영어 단일 언어 버전 + BGM 크레딧 통합)
- youtube_upload.yaml 파일만 생성
- YouTube 업로드용 정보 포함
- 타임스탬프 자동 통합
- BGM 라이선스 정보를 assets/bgm 폴더에서 직접 읽어서 추가
"""

import os
import json
import yaml
from pathlib import Path
from typing import Dict, List, Optional
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MetadataGenerator:
    def __init__(self, session_dir: str):
        self.session_dir = Path(session_dir)
        self.config_dir = Path("config")
        self.assets_dir = Path("assets")
        self.bgm_dir = self.assets_dir / "bgm"
        
        # 토픽 정보 로드
        self.topic_info = self._load_topic_info()
    
    def _load_topic_info(self) -> str:
        """세션별 topic_info.yaml 로드 (두 가지 구조 지원)"""
        topic_file = self.session_dir / "topic_info.yaml"
        if topic_file.exists():
            logger.info(f"Loading topic info from: {topic_file}")
            with open(topic_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
                
                # 형식 1: topic.titles.en 구조
                if isinstance(data, dict) and 'topic' in data:
                    topic_data = data['topic']
                    if isinstance(topic_data, dict) and 'titles' in topic_data:
                        title = topic_data['titles'].get('en', '')
                        if title:
                            logger.info(f"✅ Loaded English title from topic.titles.en")
                            return title.strip()
                
                # 형식 2: titles.en 구조 (최상위에 titles)
                if isinstance(data, dict) and 'titles' in data:
                    title = data['titles'].get('en', '')
                    if title:
                        logger.info(f"✅ Loaded English title from titles.en")
                        return title.strip()
                
                # 형식 3: 단순 문자열 (하위 호환성)
                if isinstance(data, str):
                    logger.info(f"✅ Loaded legacy format")
                    return data.strip()
                
                logger.warning(f"No 'en' title found in topic_info.yaml")
                return ""
        else:
            logger.info("No topic_info.yaml found")
            return ""
    
    def _load_bgm_from_assets(self) -> List[Dict]:
        """assets/bgm 폴더에서 BGM 1, 2, 3, 4 정보 로드 (license.txt에서)"""
        bgm_list = []
        
        # BGM 1, 2, 3, 4 순서로 로드
        for bgm_num in [1, 2, 3, 4]:
            bgm_folder = self.bgm_dir / str(bgm_num)
            license_file = bgm_folder / f"license{bgm_num}.txt"
            
            if license_file.exists():
                try:
                    with open(license_file, 'r', encoding='utf-8') as f:
                        license_text = f.read().strip()
                        
                        # license.txt를 그대로 BGM 크레딧으로 사용
                        bgm_list.append({
                            'number': bgm_num,
                            'license_text': license_text
                        })
                        logger.info(f"✅ Loaded BGM {bgm_num} license")
                except Exception as e:
                    logger.warning(f"Failed to load BGM {bgm_num} license: {e}")
            else:
                logger.warning(f"BGM {bgm_num} license file not found: {license_file}")
        
        if bgm_list:
            logger.info(f"📀 Total BGM loaded: {len(bgm_list)}")
        else:
            logger.warning("⚠️ No BGM license files found in assets/bgm")
        
        return bgm_list
    
    def _seconds_to_timestamp(self, seconds: float) -> str:
        """초를 MM:SS 또는 HH:MM:SS 형식으로 변환"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes:02d}:{secs:02d}"
    
    def _load_timestamps(self) -> str:
        """저장된 타임스탬프 정보를 YouTube 설명란 형식으로 변환"""
        timestamp_file = self.session_dir / "timestamps.json"
        
        if not timestamp_file.exists():
            logger.info(f"No timestamp file found")
            return ""
        
        try:
            with open(timestamp_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            timestamps = data.get('timestamps', [])
            if not timestamps:
                return ""
            
            # 타임스탬프 섹션 생성
            lines = []
            lines.append("\n\n⏱️ Timeline")
            lines.append("-" * 30)
            
            for item in timestamps:
                time_str = self._seconds_to_timestamp(item['start_time'])
                label = item.get('label', 'Section')
                lines.append(f"{time_str} {label}")
            
            return '\n'.join(lines)
            
        except Exception as e:
            logger.error(f"Error loading timestamps: {e}")
            return ""
    
    def _format_bgm_credits(self, bgm_list: List[Dict]) -> str:
        """BGM 크레딧을 포맷팅 (해시태그 밑에 들어갈 텍스트)"""
        if not bgm_list:
            return ""
        
        lines = []
        lines.append("\n\n🎵 Background Music Credits")
        lines.append("-" * 30)
        
        for bgm in bgm_list:
            license_text = bgm.get('license_text', '')
            
            if license_text:
                # license.txt 내용을 그대로 추가
                lines.append(license_text)
                
                # BGM 사이에 빈 줄 추가
                if len(bgm_list) > 1:
                    lines.append("")
        
        return '\n'.join(lines)
    
    def _get_description_template(self) -> str:
        """기본 설명 템플릿 반환"""
        # topic_info에서 제목 가져오기 (이제 단순 문자열)
        topic_title = self.topic_info if self.topic_info else "Daily English Conversation"
        
        description = f"""🌍 {topic_title}

Learn practical English through engaging world stories! Perfect for improving your listening and speaking skills.

📚 Video Structure
This video contains three parts to maximize your learning:
1️⃣ 🎧 Listen with subtitles — Guess the meaning with subtitle
2️⃣ 🗣️ Repeat practice — Practice speaking by repeating each sentence
3️⃣ 👂 Listen without subtitles — Test your comprehension

🌟 How to Use This Video
1. First, watch with subtitles to understand
2. Practice repeating after each sentence
3. Finally, try listening without subtitles
4. Repeat this process until you feel confident!

💪 Daily Practice Tips
* 📅 Watch this video at least once a day
* 🎤 Try shadowing (speaking along with the audio)
* 🎙️ Record yourself and compare
* 🎵 Focus on pronunciation and natural rhythm

📌 Subscribe for daily English lessons!
✨ New conversation videos uploaded regularly.

#LearnEnglish
#EnglishConversation
#EnglishPractice
#DailyEnglish
#ESL
#EnglishListening
#EnglishSpeaking
#EnglishLessons
#StudyEnglish
#WorldStories
"""
        
        return description
    
    def _insert_timestamps_into_description(self, description: str, timestamps_text: str) -> str:
        """설명란에 타임스탬프 삽입 - Video Structure 바로 뒤"""
        if not timestamps_text:
            return description
        
        import re
        
        # "3️⃣ 👂 Listen without subtitles" 라인 뒤에 타임스탬프 삽입
        pattern = r'(3️⃣ 👂 Listen without subtitles — Test your comprehension)'
        
        if re.search(pattern, description):
            replacement = r'\1' + timestamps_text
            description = re.sub(pattern, replacement, description)
        else:
            # 패턴을 못 찾으면 Video Structure 섹션 끝에 추가
            pattern_alt = r'(📚 Video Structure.*?)\n\n(🌟 How to Use This Video)'
            if re.search(pattern_alt, description, re.DOTALL):
                replacement = r'\1' + timestamps_text + '\n\n' + r'\2'
                description = re.sub(pattern_alt, replacement, description, flags=re.DOTALL)
            else:
                # 그래도 못 찾으면 맨 앞에 추가
                description = timestamps_text + "\n\n" + description
        
        return description
    
    def _insert_bgm_credits_into_description(self, description: str, bgm_credits_text: str) -> str:
        """설명란의 해시태그 밑에 BGM 크레딧 삽입"""
        if not bgm_credits_text:
            return description
        
        # 해시태그 라인을 찾기
        import re
        
        # 해시태그 패턴: #로 시작하는 단어들이 있는 라인
        # 마지막 해시태그 라인 찾기
        lines = description.split('\n')
        last_hashtag_idx = -1
        
        for idx, line in enumerate(lines):
            if line.strip().startswith('#'):
                last_hashtag_idx = idx
        
        if last_hashtag_idx >= 0:
            # 해시태그 라인 아래에 BGM 크레딧 삽입
            lines.insert(last_hashtag_idx + 1, bgm_credits_text)
            return '\n'.join(lines)
        else:
            # 해시태그를 못 찾으면 맨 끝에 추가
            return description + bgm_credits_text
    
    def create_metadata(self) -> bool:
        """메타데이터 생성"""
        logger.info(f"Creating metadata for English lesson")
        
        # 토픽 제목 가져오기 (이제 단순 문자열)
        topic_title = self.topic_info if self.topic_info else "Daily English Conversation"
        
        # YouTube 제목 생성
        title = f"🗣️{topic_title}|Learn English with World Stories📖"
        
        # YouTube 설명 생성
        description = self._get_description_template()
        
        # 타임스탬프 로드
        timestamps_text = self._load_timestamps()
        
        # 타임스탬프를 설명에 삽입
        if timestamps_text:
            description = self._insert_timestamps_into_description(description, timestamps_text)
            logger.info(f"✅ Added timestamps to description")
        else:
            logger.info(f"ℹ️ No timestamps found")
        
        # BGM 정보 로드 (assets 폴더에서 직접)
        bgm_list = self._load_bgm_from_assets()
        
        # BGM 크레딧 포맷팅 및 삽입
        if bgm_list:
            bgm_credits_text = self._format_bgm_credits(bgm_list)
            description = self._insert_bgm_credits_into_description(description, bgm_credits_text)
            logger.info(f"✅ Added BGM credits to description (below hashtags)")
            logger.info(f"   BGM used: {[bgm['number'] for bgm in bgm_list]}")
        else:
            logger.info(f"ℹ️ No BGM credits found")
        
        # 태그 생성 (고정 태그 사용)
        tags = [
            'learn english',
            'english learning',
            'english practice',
            'study english',
            'practice english',
            'english lessons',
            'daily english',
            'english improvement',
            'english speaking',
            'english listening',
            'english conversation',
            'english stories',
            'english vocabulary',
            'english for beginners',
            'english pronunciation',
            'english class',
            'online english',
            'english course',
            'english communication',
            'world stories'
        ]
        
        # YouTube 업로드용 정보 저장 (YAML)
        youtube_file = self.session_dir / "youtube_upload.yaml"
        youtube_data = {
            'title': title,
            'description': description,
            'tags': ', '.join(tags[:500]),  # YouTube 태그 제한
            'category_id': 27,
            'privacy_status': 'public',
            'default_language': 'en',
            'video_file': str(self.session_dir / 'video' / 'final.mp4')
        }
        
        # 썸네일 파일이 있는 경우 YAML에 추가
        thumbnail_path = self.session_dir / 'thumbnail.jpg'
        if thumbnail_path.exists():
            youtube_data['thumbnail_file'] = str(thumbnail_path)
            logger.info(f"✅ Thumbnail found: thumbnail.jpg")
        else:
            logger.info(f"ℹ️ No thumbnail found")
        
        with open(youtube_file, 'w', encoding='utf-8') as f:
            yaml.dump(youtube_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        
        logger.info(f"✅ Created youtube_upload.yaml")
        logger.info(f"  Title: {title}")
        logger.info(f"  Tags: {len(tags)} tags")
        logger.info(f"  BGM Credits: {'Yes' if bgm_list else 'No'}")
        
        return True
    
    def verify_metadata_files(self) -> Dict[str, bool]:
        """생성된 메타데이터 파일들 확인"""
        youtube_yaml = self.session_dir / "youtube_upload.yaml"
        thumbnail_jpg = self.session_dir / "thumbnail.jpg"
        timestamps_json = self.session_dir / "timestamps.json"
        
        results = {
            'youtube_upload.yaml': youtube_yaml.exists(),
            'thumbnail.jpg': thumbnail_jpg.exists(),
            'timestamps.json': timestamps_json.exists()
        }
        
        logger.info(f"\n📋 Verifying metadata files...")
        status_youtube = "✅" if results['youtube_upload.yaml'] else "❌"
        status_thumbnail = "✅" if results['thumbnail.jpg'] else "⚠️"
        status_timestamps = "✅" if results['timestamps.json'] else "⚠️"
        
        logger.info(f"  youtube_upload.yaml: {status_youtube}")
        logger.info(f"  thumbnail.jpg: {status_thumbnail}")
        logger.info(f"  timestamps.json: {status_timestamps}")
        
        return results


def generate_metadata_for_session(session_dir: str) -> bool:
    """
    특정 세션의 메타데이터 생성 (외부 호출용 함수)
    
    Args:
        session_dir: 세션 디렉토리 경로
        
    Returns:
        성공 여부
    """
    generator = MetadataGenerator(session_dir)
    return generator.create_metadata()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        session_dir = sys.argv[1]
    else:
        # 기본값: 가장 최근 세션
        from pathlib import Path
        data_dir = Path("data")
        sessions = sorted([d for d in data_dir.iterdir() if d.is_dir() and d.name != '.gitkeep'])
        if sessions:
            session_dir = str(sessions[-1])
        else:
            print("No session found in data directory")
            sys.exit(1)
    
    generator = MetadataGenerator(session_dir)
    
    print("\n" + "="*60)
    print("YouTube 영어 교육 콘텐츠 - 메타데이터 생성")
    print("="*60)
    
    # 메타데이터 생성 실행
    success = generator.create_metadata()
    
    # 생성된 파일 확인
    verification_results = generator.verify_metadata_files()
    
    # 최종 결과 표시
    print("\n" + "="*60)
    print("최종 결과")
    print("="*60)
    print(f"{'✅' if success else '❌'} 메타데이터 생성: {'Success' if success else 'Failed'}")