#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
간소화된 YouTube 업로더 v3
- data 폴더 자동 탐색
- youtube_upload.yaml 자동 감지
- 토픽 선택 UI
- 토큰 자동 생성
- 재생목록 자동 추가
- video_id 자동 저장
- 예약 업로드 지원 (미국 시간대)
"""

import os
import yaml
import pickle
import logging
from pathlib import Path
from typing import Optional, Dict, List
from datetime import datetime
from zoneinfo import ZoneInfo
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


class TopicSelector:
    """data 폴더에서 업로드 가능한 토픽을 탐색하고 선택"""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.topics = []
        self._scan_topics()
    
    def _scan_topics(self):
        """data 폴더 스캔"""
        if not self.data_dir.exists():
            logger.error(f"✗ data 폴더를 찾을 수 없습니다: {self.data_dir}")
            return
        
        for item in self.data_dir.iterdir():
            if item.is_dir() and item.name not in ['.git', '__pycache__']:
                yaml_file = item / "youtube_upload.yaml"
                video_file = item / "video" / "final.mp4"
                
                if yaml_file.exists() and video_file.exists():
                    try:
                        # YAML 파일 읽기
                        with open(yaml_file, 'r', encoding='utf-8') as f:
                            config = yaml.safe_load(f)
                        
                        # 비디오 크기 계산
                        video_size_mb = video_file.stat().st_size / (1024 * 1024)
                        
                        # 썸네일 확인
                        thumbnail_file = item / "thumbnail.jpg"
                        has_thumbnail = thumbnail_file.exists()
                        
                        self.topics.append({
                            'name': item.name,
                            'path': item,
                            'yaml_file': yaml_file,
                            'video_file': video_file,
                            'thumbnail_file': thumbnail_file if has_thumbnail else None,
                            'title': config.get('title', 'Unknown'),
                            'video_size_mb': video_size_mb,
                            'has_thumbnail': has_thumbnail,
                            'playlist_id': config.get('playlist_id', 'PLHz7x0-E0qZfOSqYiFEZMOfFYI0IlqMtI'),  # 기본값 설정
                            'config': config
                        })
                    except Exception as e:
                        logger.warning(f"토픽 '{item.name}' 처리 중 오류: {e}")
    
    def display_topics(self):
        """토픽 목록 출력"""
        if not self.topics:
            print("\n✗ 업로드 가능한 토픽이 없습니다.")
            print("  - youtube_upload.yaml 파일이 있는지 확인하세요.")
            print("  - video/final.mp4 파일이 있는지 확인하세요.")
            return
        
        print(f"\n{'='*70}")
        print("📁 업로드 가능한 토픽 목록")
        print(f"{'='*70}")
        
        for idx, topic in enumerate(self.topics, 1):
            print(f"\n[{idx}] {topic['name']}")
            print(f"    제목: {topic['title'][:60]}...")
            print(f"    비디오: {topic['video_size_mb']:.1f} MB")
            print(f"    썸네일: {'✓' if topic['has_thumbnail'] else '✗'}")
            print(f"    재생목록: {'✓' if topic['playlist_id'] else '✗'}")
        
        print(f"\n{'='*70}")
    
    def select_topic(self) -> Optional[Dict]:
        """사용자에게 토픽 선택 받기"""
        if not self.topics:
            return None
        
        self.display_topics()
        
        while True:
            choice = input(f"\n업로드할 토픽 번호를 선택하세요 (1-{len(self.topics)}, 0=취소): ").strip()
            
            if choice == '0':
                return None
            
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(self.topics):
                    return self.topics[idx]
                else:
                    print(f"✗ 1~{len(self.topics)} 사이의 번호를 입력하세요.")
            except ValueError:
                print("✗ 숫자를 입력하세요.")


class SimpleYouTubeUploader:
    """간소화된 YouTube 업로더"""
    
    SCOPES = [
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube',
        'https://www.googleapis.com/auth/youtube.force-ssl'
    ]
    
    # 미국 타임존 목록
    US_TIMEZONES = {
        'Eastern': 'America/New_York',
        'Central': 'America/Chicago',
        'Mountain': 'America/Denver',
        'Pacific': 'America/Los_Angeles',
        'Alaska': 'America/Anchorage',
        'Hawaii': 'Pacific/Honolulu'
    }
    
    def __init__(
        self,
        credentials_file: Optional[str] = None,
        token_file: Optional[str] = None
    ):
        """
        초기화
        
        Args:
            credentials_file: OAuth 2.0 클라이언트 시크릿 파일 경로
            token_file: 액세스 토큰 저장 파일 경로
        """
        # 스크립트 위치 기준으로 경로 설정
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
        """OAuth 2.0 인증 처리"""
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
        
        # 토큰이 없거나 유효하지 않으면 새로 생성
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                logger.info("토큰 갱신 중...")
                try:
                    creds.refresh(Request())
                    logger.info("✓ 토큰 갱신 완료")
                except Exception as e:
                    logger.warning(f"토큰 갱신 실패: {e}")
                    creds = None
            
            # 새로운 토큰 생성
            if not creds:
                if not os.path.exists(self.credentials_file):
                    raise FileNotFoundError(
                        f"credentials 파일을 찾을 수 없습니다: {self.credentials_file}\n"
                        f"Google Cloud Console에서 OAuth 2.0 클라이언트 ID를 생성하고\n"
                        f"다운로드한 JSON 파일을 '{self.credentials_file}' 경로에 저장하세요."
                    )
                
                # 토큰 생성 안내
                print(f"\n{'='*70}")
                print("🔄 YouTube 채널 토큰 생성")
                print(f"{'='*70}")
                print(f"📂 작업 디렉토리: {Path(self.token_file).parent.absolute()}")
                print(f"{'='*70}")
                print("\n토큰 파일이 없습니다. 새로운 토큰을 생성해야 합니다.")
                print("")
                print("📌 진행 과정:")
                print("1. 브라우저가 자동으로 열립니다")
                print("2. Google 계정으로 로그인하세요")
                print("3. YouTube 채널을 선택하세요 (여러 채널이 있는 경우)")
                print("4. 권한 승인을 완료하세요")
                print("")
                print(f"💾 토큰 저장 위치: {self.token_file}")
                print(f"{'='*70}")
                
                confirm = input("\n토큰 생성을 진행하시겠습니까? (y/N): ").strip().lower()
                if confirm not in ['y', 'yes', '예']:
                    print("\n👋 토큰 생성을 취소했습니다.")
                    raise SystemExit("사용자가 토큰 생성을 취소했습니다.")
                
                print(f"\n🔄 토큰 생성 중...")
                print("브라우저가 열립니다. 해당 채널 계정으로 로그인하세요.\n")
                
                try:
                    # config 폴더 생성
                    Path(self.token_file).parent.mkdir(parents=True, exist_ok=True)
                    
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self.credentials_file,
                        self.SCOPES
                    )
                    creds = flow.run_local_server(port=0)
                    
                    # 토큰 저장
                    with open(self.token_file, 'wb') as token:
                        pickle.dump(creds, token)
                    
                    print(f"\n✓ 토큰 생성 완료!")
                    print(f"💾 토큰 저장됨: {self.token_file}")
                    print(f"{'='*70}\n")
                    
                except Exception as e:
                    print(f"\n✗ 토큰 생성 실패: {e}")
                    raise
        
        # YouTube API 클라이언트 생성
        self.youtube = build('youtube', 'v3', credentials=creds)
        logger.info("✓ YouTube API 인증 완료")
    
    def parse_us_datetime(self, date_str: str, time_str: str, timezone: str) -> datetime:
        """
        미국 현지 시간을 UTC로 변환
        
        Args:
            date_str: 날짜 (YYYY-MM-DD)
            time_str: 시간 (HH:MM)
            timezone: 타임존 (Eastern, Pacific 등)
        
        Returns:
            UTC datetime 객체
        """
        if timezone not in self.US_TIMEZONES:
            raise ValueError(f"지원하지 않는 타임존: {timezone}. 사용 가능: {list(self.US_TIMEZONES.keys())}")
        
        # 미국 타임존으로 datetime 생성
        tz = ZoneInfo(self.US_TIMEZONES[timezone])
        dt_str = f"{date_str} {time_str}"
        local_dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
        local_dt = local_dt.replace(tzinfo=tz)
        
        # UTC로 변환
        utc_dt = local_dt.astimezone(ZoneInfo('UTC'))
        
        return utc_dt
    
    def upload_from_topic(
        self, 
        topic: Dict, 
        scheduled_time: Optional[datetime] = None
    ) -> Optional[str]:
        """
        토픽 정보로부터 비디오 업로드
        
        Args:
            topic: TopicSelector에서 선택한 토픽 정보
            scheduled_time: 예약 시간 (UTC, None이면 즉시 공개)
        
        Returns:
            업로드된 비디오 ID (실패 시 None)
        """
        config = topic['config']
        video_path = topic['video_file']
        thumbnail_path = topic['thumbnail_file']
        
        logger.info(f"\n{'='*70}")
        logger.info(f"📹 비디오 업로드 시작")
        logger.info(f"{'='*70}")
        logger.info(f"토픽: {topic['name']}")
        logger.info(f"제목: {config['title']}")
        logger.info(f"비디오: {video_path} ({topic['video_size_mb']:.1f} MB)")
        logger.info(f"썸네일: {thumbnail_path if thumbnail_path else '없음'}")
        
        # 예약 시간 설정
        if scheduled_time:
            privacy_status = 'private'
            publish_at = scheduled_time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            logger.info(f"예약 시간: {scheduled_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        else:
            privacy_status = config.get('privacy_status', 'public')
            publish_at = None
        
        # 업로드 요청 생성
        body = {
            'snippet': {
                'title': config['title'],
                'description': config['description'],
                'tags': config.get('tags', []),
                'categoryId': str(config.get('category_id', '27')),
                'defaultLanguage': config.get('default_language', 'en')
            },
            'status': {
                'privacyStatus': privacy_status,
                'selfDeclaredMadeForKids': False
            }
        }
        
        # 예약 시간 추가
        if publish_at:
            body['status']['publishAt'] = publish_at
        
        try:
            # 비디오 업로드
            logger.info("\n📤 업로드 중...")
            media = MediaFileUpload(
                str(video_path),
                chunksize=-1,
                resumable=True,
                mimetype='video/mp4'
            )
            
            request = self.youtube.videos().insert(
                part=','.join(body.keys()),
                body=body,
                media_body=media
            )
            
            response = self._resumable_upload(request)
            video_id = response['id']
            
            logger.info(f"\n✓ 비디오 업로드 완료!")
            logger.info(f"Video ID: {video_id}")
            logger.info(f"URL: https://youtube.com/watch?v={video_id}")
            
            if scheduled_time:
                logger.info(f"⏰ 예약 공개: {scheduled_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            
            # 썸네일 업로드
            if thumbnail_path and thumbnail_path.exists():
                self._upload_thumbnail(video_id, str(thumbnail_path))
            
            # 재생목록 추가 (고정 재생목록 ID 사용)
            playlist_id = config.get('playlist_id') or 'PLHz7x0-E0qZfOSqYiFEZMOfFYI0IlqMtI'
            self.add_to_playlist(video_id, playlist_id)
            
            logger.info(f"\n{'='*70}")
            logger.info(f"✅ 모든 작업 완료!")
            logger.info(f"{'='*70}")
            
            return video_id
            
        except HttpError as e:
            logger.error(f"\n✗ YouTube API 오류: {e}")
            return None
        except Exception as e:
            logger.error(f"\n✗ 업로드 실패: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _resumable_upload(self, request):
        """재개 가능한 업로드 실행"""
        response = None
        last_progress = -1
        
        while response is None:
            try:
                status, response = request.next_chunk()
                if status:
                    progress = int(status.progress() * 100)
                    # 10% 단위로만 출력
                    if progress // 10 > last_progress // 10:
                        logger.info(f"  진행률: {progress}%")
                        last_progress = progress
            except HttpError as e:
                if e.resp.status in [500, 502, 503, 504]:
                    logger.warning(f"  일시적 오류 발생, 재시도 중...")
                    continue
                else:
                    raise
        
        return response
    
    def _upload_thumbnail(self, video_id: str, thumbnail_path: str):
        """썸네일 업로드"""
        try:
            logger.info("\n🖼️  썸네일 업로드 중...")
            self.youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(thumbnail_path)
            ).execute()
            logger.info("✓ 썸네일 업로드 완료")
        except Exception as e:
            logger.warning(f"✗ 썸네일 업로드 실패: {e}")
    
    def add_to_playlist(self, video_id: str, playlist_id: str) -> bool:
        """
        재생목록에 비디오 추가
        
        Args:
            video_id: 비디오 ID
            playlist_id: 재생목록 ID
        
        Returns:
            성공 여부
        """
        try:
            logger.info(f"\n📋 재생목록에 추가 중...")
            
            request = self.youtube.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": playlist_id,
                        "resourceId": {
                            "kind": "youtube#video",
                            "videoId": video_id
                        }
                    }
                }
            )
            
            request.execute()
            logger.info(f"✓ 재생목록에 추가 완료")
            logger.info(f"재생목록: https://www.youtube.com/playlist?list={playlist_id}")
            return True
            
        except HttpError as e:
            logger.error(f"✗ 재생목록 추가 실패: {e}")
            return False
        except Exception as e:
            logger.error(f"✗ 재생목록 추가 실패: {e}")
            return False


def load_upload_schedule(schedule_file: str = "upload_schedule.yaml") -> Optional[Dict]:
    """
    업로드 스케줄 파일 로드
    
    Args:
        schedule_file: 스케줄 파일 경로
    
    Returns:
        스케줄 딕셔너리 (date, time, timezone 포함, 없으면 None)
    """
    # 스크립트와 같은 디렉토리에서 찾기
    script_dir = Path(__file__).parent
    schedule_path = script_dir / schedule_file
    
    logger.info(f"스케줄 파일 확인 중: {schedule_path.absolute()}")
    
    if not schedule_path.exists():
        logger.info("스케줄 파일이 존재하지 않습니다.")
        return None
    
    try:
        with open(schedule_path, 'r', encoding='utf-8') as f:
            schedule = yaml.safe_load(f)
        
        logger.info(f"스케줄 파일 로드 성공: {schedule}")
        
        # 필수 필드 확인
        if not all(key in schedule for key in ['date', 'time', 'timezone']):
            logger.warning("스케줄 파일에 필수 필드가 없습니다 (date, time, timezone)")
            return None
        
        logger.info("스케줄 검증 완료")
        return schedule
    except Exception as e:
        logger.warning(f"스케줄 파일 로드 실패: {e}")
        return None


def main():
    """메인 함수"""
    print("=" * 70)
    print("YouTube 자동 업로더 v3 (예약 업로드 지원)")
    print("=" * 70)
    
    try:
        # 토픽 선택
        selector = TopicSelector(data_dir="data")
        topic = selector.select_topic()
        
        if not topic:
            print("\n👋 업로드를 취소했습니다.")
            return
        
        print(f"\n{'='*70}")
        print("🔍 스케줄 파일 확인 중...")
        print(f"{'='*70}")
        
        # 스케줄 확인 및 자동 적용
        schedule = load_upload_schedule()
        scheduled_time = None
        uploader = SimpleYouTubeUploader()
        
        if schedule:
            date_str = schedule.get('date')
            time_str = schedule.get('time')
            timezone = schedule.get('timezone', 'Pacific')
            
            print(f"\n{'='*70}")
            print("⏰ 예약 업로드 스케줄 발견")
            print(f"{'='*70}")
            print(f"날짜: {date_str}")
            print(f"시간: {time_str}")
            print(f"타임존: {timezone} (US)")
            print(f"{'='*70}")
            
            use_schedule = input("\n스케줄대로 예약 업로드 하시겠습니까? (Y/n): ").strip().lower()
            if use_schedule not in ['n', 'no', '아니오']:
                scheduled_time = uploader.parse_us_datetime(date_str, time_str, timezone)
                
                # 현재 시간과 비교
                now = datetime.now(ZoneInfo('UTC'))
                if scheduled_time <= now:
                    print(f"\n⚠️  경고: 예약 시간이 과거입니다. 즉시 공개됩니다.")
                    scheduled_time = None
        
        # 최종 확인
        print(f"\n{'='*70}")
        print("⚠️  업로드 최종 확인")
        print(f"{'='*70}")
        print(f"토픽: {topic['name']}")
        print(f"제목: {topic['title']}")
        print(f"크기: {topic['video_size_mb']:.1f} MB")
        if scheduled_time:
            print(f"예약: {scheduled_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        else:
            print(f"공개: 즉시")
        
        confirm = input("\n업로드를 시작하시겠습니까? (y/N): ").strip().lower()
        if confirm not in ['y', 'yes', '예']:
            print("\n👋 업로드를 취소했습니다.")
            return
        
        video_id = uploader.upload_from_topic(topic, scheduled_time)
        
        if video_id:
            # video_id 저장
            video_id_file = topic['path'] / "video_id.txt"
            with open(video_id_file, 'w', encoding='utf-8') as f:
                f.write(video_id)
            
            print(f"\n{'='*70}")
            print(f"✅ 업로드 성공!")
            print(f"{'='*70}")
            print(f"Video ID: {video_id}")
            print(f"비디오 URL: https://youtube.com/watch?v={video_id}")
            print(f"Video ID 저장: {video_id_file}")
            if scheduled_time:
                print(f"⏰ 예약 공개: {scheduled_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            print(f"\n💡 다국어 자막/메타데이터 추가:")
            print(f"   python uploader_subtitle.py {topic['path']}")
        else:
            print("\n✗ 업로드 실패")
            return 1
            
    except FileNotFoundError as e:
        print(f"\n✗ 오류: {e}")
        print("\n📌 설정 방법:")
        print("1. Google Cloud Console 접속: https://console.cloud.google.com")
        print("2. 프로젝트 생성 및 YouTube Data API v3 활성화")
        print("3. OAuth 2.0 클라이언트 ID 생성 (데스크톱 앱)")
        print("4. JSON 파일 다운로드 후 'config/client_secrets.json'으로 저장")
        return 1
    except KeyboardInterrupt:
        print("\n\n👋 사용자가 중단했습니다.")
        return 1
    except Exception as e:
        print(f"\n✗ 오류 발생: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main() or 0)