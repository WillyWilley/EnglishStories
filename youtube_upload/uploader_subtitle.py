#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
YouTube 다국어 자막 및 메타데이터 업데이트
이미 업로드된 비디오에 다국어 자막 및 제목/설명 추가

사용법:
  1. 자동 감지 (video_id.txt에서 읽기):
     python uploader_subtitle.py data/Three_richest_people
     
  2. video_id 직접 지정:
     python uploader_subtitle.py dQw4w9WgXcQ data/Three_richest_people
     
  3. YouTube URL 사용:
     python uploader_subtitle.py https://youtube.com/watch?v=dQw4w9WgXcQ data/Three_richest_people
     
  4. 대화형 모드:
     python uploader_subtitle.py
"""

import os
import sys
import re
import yaml
import pickle
import logging
from pathlib import Path
from typing import Optional, Dict, List
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 지원 언어 목록 (영어 제외) - 베트남어부터 테스트
SUPPORTED_LANGUAGES = ['vi', 'id', 'ar', 'ko', 'ja', 'zh', 'es', 'pt', 'hi']

# 언어별 자막 이름 매핑 (YouTube가 자동으로 표시하는 이름과 동일하게)
LANGUAGE_NAMES = {
    'en': 'English',
    'ko': '한국어',
    'ja': '日本語',
    'zh': '中文',
    'es': 'Español',
    'pt': 'Português',
    'hi': 'हिन्दी',
    'vi': 'Tiếng Việt',
    'id': 'Bahasa Indonesia',
    'ar': 'العربية'
}


class MultilingualUpdater:
    """YouTube 다국어 자막 및 메타데이터 업데이트"""
    
    SCOPES = [
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube',
        'https://www.googleapis.com/auth/youtube.force-ssl'
    ]
    
    # YouTube Localization API용 언어 코드 매핑 (자막은 기본 코드 사용)
    LOCALIZATION_LANGUAGE_MAPPING = {
        'zh': 'zh-Hans',   # 중국어 간체
        'id': 'in',        # 인도네시아어
        'pt': 'pt-BR',     # 포르투갈어 (브라질)
    }
    
    def __init__(
        self,
        credentials_file: Optional[str] = None,
        token_file: Optional[str] = None
    ):
        """
        초기화
        
        Args:
            credentials_file: OAuth 2.0 클라이언트 시크릿 파일
            token_file: 액세스 토큰 파일 (uploader.py와 공유)
        """
        # uploader.py와 같은 경로 사용
        script_dir = Path(__file__).parent
        
        if credentials_file is None:
            self.credentials_file = str(script_dir / 'config' / 'client_secrets.json')
        else:
            self.credentials_file = credentials_file
            
        if token_file is None:
            self.token_file = str(script_dir / 'config' / 'token.pickle')
        else:
            self.token_file = token_file
        
        self.youtube = None
        
        # 인증
        self._authenticate()
    
    def _authenticate(self):
        """OAuth 2.0 인증 (uploader.py와 동일)"""
        creds = None
        
        # 기존 토큰 로드
        if os.path.exists(self.token_file):
            logger.info(f"✓ 기존 토큰 로드: {self.token_file}")
            try:
                with open(self.token_file, 'rb') as token:
                    creds = pickle.load(token)
            except Exception as e:
                logger.warning(f"토큰 로드 실패: {e}")
                creds = None
        
        # 토큰 검증 및 갱신
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("토큰 갱신 중...")
                try:
                    creds.refresh(Request())
                    logger.info("✓ 토큰 갱신 완료")
                except Exception as e:
                    logger.warning(f"토큰 갱신 실패: {e}")
                    creds = None
            
            # 새 토큰 생성
            if not creds:
                if not os.path.exists(self.credentials_file):
                    raise FileNotFoundError(
                        f"credentials 파일을 찾을 수 없습니다: {self.credentials_file}"
                    )
                
                logger.info("새 토큰 생성 중...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file,
                    self.SCOPES
                )
                creds = flow.run_local_server(port=0)
                
                # 토큰 저장
                Path(self.token_file).parent.mkdir(parents=True, exist_ok=True)
                with open(self.token_file, 'wb') as token:
                    pickle.dump(creds, token)
                logger.info(f"✓ 토큰 저장: {self.token_file}")
        
        # YouTube API 클라이언트
        self.youtube = build('youtube', 'v3', credentials=creds)
        logger.info("✓ YouTube API 인증 완료")
    
    def load_metadata(self, project_path: Path, lang_code: str) -> Optional[Dict]:
        """메타데이터 YAML 파일 로드"""
        # 영어는 루트, 다국어는 youtube_metadata 폴더
        if lang_code == 'en':
            yaml_file = project_path / "youtube_upload.yaml"
        else:
            yaml_file = project_path / "youtube_metadata" / f"youtube_upload_{lang_code}.yaml"
        
        if not yaml_file.exists():
            logger.warning(f"  ✗ 메타데이터 파일 없음: {yaml_file.name}")
            return None
        
        try:
            with open(yaml_file, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"  ✗ YAML 로드 실패 ({yaml_file.name}): {e}")
            return None
    
    def upload_caption(
        self,
        video_id: str,
        subtitle_file: Path,
        lang_code: str,
        replace: bool = False
    ) -> bool:
        """
        자막 업로드
        
        Args:
            video_id: 비디오 ID
            subtitle_file: 자막 파일 경로
            lang_code: 언어 코드 (예: ko, ja, zh)
            replace: 기존 자막이 있으면 삭제 후 재업로드
        
        Returns:
            성공 여부
        """
        if not subtitle_file.exists():
            logger.warning(f"  ✗ 자막 파일 없음: {subtitle_file.name}")
            return False
        
        try:
            # 기존 자막 확인 및 삭제
            if replace:
                try:
                    existing_captions = self.youtube.captions().list(
                        part="snippet",
                        videoId=video_id
                    ).execute()
                    
                    for item in existing_captions.get("items", []):
                        if item["snippet"]["language"] == lang_code:
                            caption_id = item["id"]
                            self.youtube.captions().delete(id=caption_id).execute()
                            logger.info(f"  ✓ 기존 {lang_code} 자막 삭제")
                except:
                    pass  # 기존 자막이 없으면 무시
            
            # 자막 업로드 - name을 현지 언어명으로 설정
            language_name = LANGUAGE_NAMES.get(lang_code, f'{lang_code.upper()}')
            
            body = {
                'snippet': {
                    'videoId': video_id,
                    'language': lang_code,
                    'name': language_name,  # ← 수정: 현지 언어명 사용
                    'isDraft': False
                }
            }
            
            media = MediaFileUpload(
                str(subtitle_file),
                mimetype='application/octet-stream',
                resumable=True
            )
            
            self.youtube.captions().insert(
                part='snippet',
                body=body,
                media_body=media
            ).execute()
            
            logger.info(f"  ✓ {lang_code} ({language_name}): {subtitle_file.name}")
            return True
        
        except HttpError as e:
            if e.resp.status == 400:
                logger.warning(f"  ✗ {lang_code}: 이미 자막이 있습니다 (replace=True로 재시도)")
            else:
                logger.error(f"  ✗ {lang_code} 자막 업로드 실패: {e}")
            return False
        
        except Exception as e:
            logger.error(f"  ✗ {lang_code} 자막 업로드 오류: {e}")
            return False
    
    def upload_all_captions(
        self,
        video_id: str,
        project_path: Path,
        replace: bool = False
    ) -> Dict[str, bool]:
        """
        모든 언어 자막 업로드
        
        Args:
            video_id: 비디오 ID
            project_path: 프로젝트 폴더 경로
            replace: 기존 자막 덮어쓰기
        
        Returns:
            언어별 성공 여부 딕셔너리
        """
        logger.info(f"\n{'='*70}")
        logger.info(f"📝 자막 업로드 (10개 언어)")
        logger.info(f"{'='*70}")
        
        subtitles_dir = project_path / "subtitles"
        
        if not subtitles_dir.exists():
            logger.error(f"✗ subtitles 폴더를 찾을 수 없습니다: {subtitles_dir}")
            return {}
        
        results = {}
        
        # 영어 자막 (final_en.srt)
        en_subtitle = subtitles_dir / "final_en.srt"
        results['en'] = self.upload_caption(video_id, en_subtitle, 'en', replace)
        
        # 다국어 자막 (final_{lang}.srt)
        for lang_code in SUPPORTED_LANGUAGES:
            subtitle_file = subtitles_dir / f"final_{lang_code}.srt"
            results[lang_code] = self.upload_caption(video_id, subtitle_file, lang_code, replace)
        
        # 결과 요약
        success_count = sum(results.values())
        total_count = len(results)
        
        logger.info(f"\n자막 업로드 완료: {success_count}/{total_count}개 성공")
        
        return results
    
    def set_localization(
        self,
        video_id: str,
        lang_code: str,
        title: str,
        description: str
    ) -> bool:
        """
        특정 언어의 제목 및 설명 설정
        
        Args:
            video_id: 비디오 ID
            lang_code: 언어 코드
            title: 제목
            description: 설명
        
        Returns:
            성공 여부
        """
        # Localization API용 언어 코드 매핑 (자막과 다를 수 있음)
        api_lang_code = self.LOCALIZATION_LANGUAGE_MAPPING.get(lang_code, lang_code)
        
        try:
            # Localization 설정
            body = {
                'id': video_id,
                'localizations': {
                    api_lang_code: {  # ← 매핑된 언어 코드 사용
                        'title': title,
                        'description': description
                    }
                }
            }
            
            self.youtube.videos().update(
                part='localizations',
                body=body
            ).execute()
            
            # 제목 미리보기 (50자만)
            title_preview = title[:50] + "..." if len(title) > 50 else title
            logger.info(f"  ✓ {lang_code} → {api_lang_code}: {title_preview}")
            return True
        
        except HttpError as e:
            logger.error(f"  ✗ {lang_code} → {api_lang_code}: Localization 실패: {e}")
            return False
        
        except Exception as e:
            logger.error(f"  ✗ {lang_code} → {api_lang_code}: Localization 오류: {e}")
            return False
    
    def set_all_localizations(
        self,
        video_id: str,
        project_path: Path
    ) -> Dict[str, bool]:
        """
        모든 언어 Localization 설정 (한 번에)
        
        Args:
            video_id: 비디오 ID
            project_path: 프로젝트 폴더 경로
        
        Returns:
            언어별 성공 여부 딕셔너리
        """
        logger.info(f"\n{'='*70}")
        logger.info(f"🌍 다국어 제목/설명 설정 (9개 언어)")
        logger.info(f"{'='*70}")
        
        # 모든 언어의 localization 데이터를 모음
        all_localizations = {}
        results = {}
        
        # 영어는 제외 (원본 비디오가 영어)
        for lang_code in SUPPORTED_LANGUAGES:
            # 메타데이터 로드
            metadata = self.load_metadata(project_path, lang_code)
            
            if not metadata:
                results[lang_code] = False
                logger.warning(f"  ✗ {lang_code}: 메타데이터 없음")
                continue
            
            title = metadata.get('title', '')
            description = metadata.get('description', '')
            
            if not title or not description:
                logger.warning(f"  ✗ {lang_code}: 제목 또는 설명이 없습니다")
                results[lang_code] = False
                continue
            
            # API용 언어 코드 변환
            api_lang_code = self.LOCALIZATION_LANGUAGE_MAPPING.get(lang_code, lang_code)
            
            # localization 데이터 추가
            all_localizations[api_lang_code] = {
                'title': title,
                'description': description
            }
            
            results[lang_code] = True
            
            # 로그 출력
            title_preview = title[:50] + "..." if len(title) > 50 else title
            logger.info(f"  ✓ {lang_code} → {api_lang_code}: {title_preview}")
        
        # 모든 언어를 한 번에 업데이트
        if all_localizations:
            try:
                body = {
                    'id': video_id,
                    'localizations': all_localizations  # ← 모든 언어 한 번에!
                }
                
                self.youtube.videos().update(
                    part='localizations',
                    body=body
                ).execute()
                
                logger.info(f"\n✅ 모든 Localization을 한 번에 업데이트 완료!")
                
            except Exception as e:
                logger.error(f"\n❌ Localization 업데이트 실패: {e}")
                # 모두 실패로 표시
                for lang_code in results:
                    results[lang_code] = False
        
        # 결과 요약
        success_count = sum(results.values())
        total_count = len(results)
        
        logger.info(f"\nLocalization 설정 완료: {success_count}/{total_count}개 성공")
        
        return results
    
    def update_from_project(
        self,
        video_id: str,
        project_path: Path,
        replace_captions: bool = False
    ) -> bool:
        """
        프로젝트 폴더에서 모든 메타데이터 업데이트
        
        Args:
            video_id: 비디오 ID
            project_path: 프로젝트 폴더 경로
            replace_captions: 기존 자막 덮어쓰기
        
        Returns:
            성공 여부
        """
        try:
            logger.info(f"\n{'='*70}")
            logger.info(f"🎬 YouTube 비디오 업데이트 시작")
            logger.info(f"{'='*70}")
            logger.info(f"Video ID: {video_id}")
            logger.info(f"프로젝트: {project_path.name}")
            logger.info(f"URL: https://youtube.com/watch?v={video_id}")
            
            # 1. 자막 업로드 (10개 언어)
            caption_results = self.upload_all_captions(video_id, project_path, replace_captions)
            
            # 2. Localization 설정 (9개 언어)
            localization_results = self.set_all_localizations(video_id, project_path)
            
            # 최종 결과
            logger.info(f"\n{'='*70}")
            logger.info(f"✅ 업데이트 완료!")
            logger.info(f"{'='*70}")
            logger.info(f"Video ID: {video_id}")
            logger.info(f"URL: https://youtube.com/watch?v={video_id}")
            logger.info(f"\n자막: {sum(caption_results.values())}/{len(caption_results)}개")
            logger.info(f"Localization: {sum(localization_results.values())}/{len(localization_results)}개")
            
            return True
        
        except Exception as e:
            logger.error(f"\n❌ 오류 발생: {e}")
            import traceback
            traceback.print_exc()
            return False


def extract_video_id(text: str) -> Optional[str]:
    """
    video_id 또는 YouTube URL에서 video_id 추출
    
    Args:
        text: video_id 또는 YouTube URL
    
    Returns:
        video_id (11자리) 또는 None
    """
    # 이미 video_id 형식인 경우 (11자리 영숫자)
    if re.match(r'^[a-zA-Z0-9_-]{11}$', text):
        return text
    
    # YouTube URL에서 추출
    patterns = [
        r'(?:v=|/)([a-zA-Z0-9_-]{11})',  # ?v= 또는 /
        r'youtu\.be/([a-zA-Z0-9_-]{11})',  # youtu.be 단축 URL
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    
    return None


def load_video_id_from_file(project_path: Path) -> Optional[str]:
    """
    프로젝트 폴더에서 video_id.txt 로드
    
    Args:
        project_path: 프로젝트 폴더 경로
    
    Returns:
        video_id 또는 None
    """
    video_id_file = project_path / "video_id.txt"
    
    if not video_id_file.exists():
        return None
    
    try:
        video_id = video_id_file.read_text().strip()
        return video_id if video_id else None
    except:
        return None


def select_project_interactive():
    """대화형 프로젝트 선택"""
    data_dir = Path("../data")  # youtube_upload 폴더 기준
    
    if not data_dir.exists():
        data_dir = Path("data")  # 루트 기준
    
    if not data_dir.exists():
        print("❌ data 폴더를 찾을 수 없습니다")
        return None
    
    # 유효한 프로젝트 찾기 (subtitles 폴더와 youtube_metadata 폴더가 있는 것)
    projects = []
    for folder in data_dir.iterdir():
        if folder.is_dir():
            subtitles_dir = folder / "subtitles"
            metadata_dir = folder / "youtube_metadata"
            
            if subtitles_dir.exists() and metadata_dir.exists():
                projects.append(folder)
    
    if not projects:
        print("❌ 업데이트 가능한 프로젝트가 없습니다")
        print("   (subtitles/ 와 youtube_metadata/ 폴더 필요)")
        return None
    
    if len(projects) == 1:
        print(f"✓ 프로젝트 자동 선택: {projects[0].name}")
        return projects[0]
    
    # 여러 프로젝트가 있으면 선택
    print("\n📁 업데이트 가능한 프로젝트:")
    for i, proj in enumerate(projects, 1):
        # video_id.txt 확인
        has_video_id = (proj / "video_id.txt").exists()
        print(f"  {i}. {proj.name} {'[video_id ✓]' if has_video_id else ''}")
    
    while True:
        try:
            choice = input(f"\n프로젝트 선택 (1-{len(projects)}, 0=취소): ").strip()
            
            if choice == '0':
                return None
            
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                return projects[idx]
            else:
                print(f"✗ 1~{len(projects)} 사이의 번호를 입력하세요.")
        except (ValueError, KeyboardInterrupt):
            return None


def main():
    """메인 함수"""
    print("=" * 70)
    print("YouTube 다국어 자막 및 메타데이터 업데이트")
    print("=" * 70)
    
    video_id = None
    project_path = None
    
    try:
        # 커맨드라인 인자 파싱
        if len(sys.argv) == 1:
            # 대화형 모드
            project_path = select_project_interactive()
            if not project_path:
                print("\n👋 프로젝트가 선택되지 않았습니다")
                return 0
            
            # video_id 자동 감지
            video_id = load_video_id_from_file(project_path)
            
            if not video_id:
                # 수동 입력
                print(f"\n프로젝트: {project_path.name}")
                user_input = input("Video ID 또는 YouTube URL 입력: ").strip()
                video_id = extract_video_id(user_input)
        
        elif len(sys.argv) == 2:
            # python uploader_subtitle.py PROJECT_PATH
            project_path = Path(sys.argv[1])
            video_id = load_video_id_from_file(project_path)
            
            if not video_id:
                print(f"✗ video_id.txt 파일이 없습니다: {project_path}/video_id.txt")
                user_input = input("Video ID 또는 YouTube URL 입력: ").strip()
                video_id = extract_video_id(user_input)
        
        elif len(sys.argv) == 3:
            # python uploader_subtitle.py VIDEO_ID PROJECT_PATH
            # 또는
            # python uploader_subtitle.py PROJECT_PATH VIDEO_ID
            arg1 = sys.argv[1]
            arg2 = sys.argv[2]
            
            # 첫 번째가 video_id인지 확인
            if Path(arg1).exists():
                project_path = Path(arg1)
                video_id = extract_video_id(arg2)
            elif Path(arg2).exists():
                video_id = extract_video_id(arg1)
                project_path = Path(arg2)
            else:
                print(f"✗ 프로젝트 폴더를 찾을 수 없습니다")
                return 1
        
        else:
            print("사용법:")
            print("  python uploader_subtitle.py")
            print("  python uploader_subtitle.py PROJECT_PATH")
            print("  python uploader_subtitle.py VIDEO_ID PROJECT_PATH")
            print("  python uploader_subtitle.py https://youtube.com/watch?v=VIDEO_ID PROJECT_PATH")
            return 1
        
        # 유효성 검사
        if not video_id:
            print("✗ 유효한 Video ID를 찾을 수 없습니다")
            return 1
        
        if not project_path or not project_path.exists():
            print(f"✗ 프로젝트 폴더를 찾을 수 없습니다: {project_path}")
            return 1
        
        # 필수 폴더 확인
        subtitles_dir = project_path / "subtitles"
        metadata_dir = project_path / "youtube_metadata"
        
        if not subtitles_dir.exists():
            print(f"✗ subtitles 폴더가 없습니다: {subtitles_dir}")
            return 1
        
        if not metadata_dir.exists():
            print(f"✗ youtube_metadata 폴더가 없습니다: {metadata_dir}")
            return 1
        
        # 최종 확인
        print(f"\n{'='*70}")
        print(f"⚠️  업데이트 최종 확인")
        print(f"{'='*70}")
        print(f"Video ID: {video_id}")
        print(f"프로젝트: {project_path.name}")
        print(f"URL: https://youtube.com/watch?v={video_id}")
        print(f"\n작업 내용:")
        print(f"  - 자막 업로드: 10개 언어 (en + 9개)")
        print(f"  - 제목/설명 추가: 9개 언어")
        
        confirm = input("\n업데이트를 시작하시겠습니까? (y/N): ").strip().lower()
        if confirm not in ['y', 'yes', '예']:
            print("\n👋 업데이트를 취소했습니다")
            return 0
        
        # 업데이트 실행
        updater = MultilingualUpdater()
        success = updater.update_from_project(video_id, project_path, replace_captions=True)
        
        return 0 if success else 1
    
    except FileNotFoundError as e:
        print(f"\n✗ 오류: {e}")
        return 1
    except KeyboardInterrupt:
        print("\n\n👋 사용자가 중단했습니다")
        return 1
    except Exception as e:
        print(f"\n✗ 오류 발생: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())