"""
이미지 추출 모듈
shorts.pptx에서 Scene별 이미지를 PNG로 추출
"""

import time
import logging
from pathlib import Path
from typing import Optional
from PIL import Image

logger = logging.getLogger(__name__)


class ShortsImageExtractor:
    """Shorts PPT에서 이미지 추출"""
    
    # 추출 설정
    EXPORT_SCALE = 2.0  # 원본 × 2배 크기로 추출
    PNG_COMPRESSION = 6  # PNG 압축 레벨 (0-9)
    PNG_OPTIMIZE = True
    MAX_DIMENSION = 2160  # 최대 크기
    
    def __init__(self, session_path: Path):
        """
        초기화
        
        Args:
            session_path: 세션 경로
        """
        self.session_path = Path(session_path)
        self.pptx_file = self.session_path / "shorts.pptx"
        self.output_dir = self.session_path / "images_shorts"
        self.output_dir.mkdir(exist_ok=True)
        
        logger.info(f"✅ ShortsImageExtractor 초기화")
        logger.info(f"   PPT: {self.pptx_file.name}")
        logger.info(f"   출력: {self.output_dir}")
    
    def extract_all(self, scene_count: int, overwrite: bool = False) -> bool:
        """
        모든 Scene 이미지 추출
        
        Args:
            scene_count: 추출할 Scene 개수
            overwrite: 기존 파일 덮어쓰기 여부
            
        Returns:
            성공 여부
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"📸 shorts.pptx 이미지 추출")
        logger.info(f"   Scene 개수: {scene_count}개")
        logger.info(f"   배율: ×{self.EXPORT_SCALE}")
        logger.info(f"{'='*60}")
        
        if not self.pptx_file.exists():
            logger.error(f"❌ PPT 파일 없음: {self.pptx_file}")
            return False
        
        try:
            # Windows PowerPoint COM 사용
            success = self._extract_with_powerpoint(scene_count, overwrite)
            
            if success:
                logger.info(f"\n✅ 이미지 추출 완료!")
                return True
            else:
                logger.error(f"\n❌ 이미지 추출 실패")
                return False
                
        except Exception as e:
            logger.error(f"❌ 추출 오류: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _extract_with_powerpoint(self, scene_count: int, overwrite: bool) -> bool:
        """PowerPoint COM으로 이미지 추출"""
        try:
            import win32com.client
            import pythoncom
            
            pythoncom.CoInitialize()
            
            logger.info(f"\n🚀 PowerPoint 시작 중...")
            
            # PowerPoint 실행
            try:
                powerpoint = win32com.client.DispatchEx("PowerPoint.Application")
            except:
                powerpoint = win32com.client.Dispatch("PowerPoint.Application")
            
            powerpoint.Visible = True
            time.sleep(1)
            
            # 파일 열기
            pptx_absolute = str(self.pptx_file.absolute()).replace('/', '\\')
            logger.info(f"📂 파일 열기: {self.pptx_file.name}")
            
            presentation = powerpoint.Presentations.Open(
                pptx_absolute,
                ReadOnly=True,
                WithWindow=True
            )
            
            slide_count = presentation.Slides.Count
            logger.info(f"📊 총 슬라이드: {slide_count}개")
            
            if scene_count > slide_count:
                logger.warning(f"⚠️ Scene 개수({scene_count})가 슬라이드 수({slide_count})보다 많음")
                scene_count = slide_count
            
            # 각 슬라이드 추출
            success_count = 0
            
            for scene_num in range(1, scene_count + 1):
                output_path = self.output_dir / f"scene_{scene_num:02d}.png"
                
                # 기존 파일 확인
                if output_path.exists() and not overwrite:
                    logger.info(f"  Scene {scene_num}: ⏭️ 이미 존재")
                    success_count += 1
                    continue
                
                logger.info(f"  Scene {scene_num}: 추출 중...")
                
                try:
                    slide = presentation.Slides(scene_num)
                    
                    # 원본 크기 × 배율
                    slide_width = int(presentation.PageSetup.SlideWidth * self.EXPORT_SCALE)
                    slide_height = int(presentation.PageSetup.SlideHeight * self.EXPORT_SCALE)
                    
                    # PNG로 추출
                    temp_path = self.output_dir / f"temp_{scene_num}.png"
                    export_path = str(temp_path.absolute()).replace('/', '\\')
                    slide.Export(export_path, "PNG", slide_width, slide_height)
                    time.sleep(0.5)
                    
                    if temp_path.exists():
                        # 최적화 및 크기 조정
                        optimized = self._optimize_image(temp_path, output_path)
                        
                        # 임시 파일 삭제
                        temp_path.unlink(missing_ok=True)
                        
                        if optimized:
                            file_size_mb = output_path.stat().st_size / (1024 * 1024)
                            logger.info(f"      ✅ 완료 ({file_size_mb:.1f} MB)")
                            success_count += 1
                        else:
                            logger.warning(f"      ⚠️ 최적화 실패")
                    else:
                        logger.warning(f"      ⚠️ 추출 실패")
                        
                except Exception as e:
                    logger.error(f"      ❌ 오류: {e}")
            
            # PowerPoint 닫기
            presentation.Close()
            powerpoint.Quit()
            pythoncom.CoUninitialize()
            
            logger.info(f"\n📊 결과: {success_count}/{scene_count}개 성공")
            
            return success_count > 0
            
        except ImportError:
            logger.error(f"❌ pywin32가 설치되지 않았습니다")
            logger.info(f"   설치: pip install pywin32")
            return False
        except Exception as e:
            logger.error(f"❌ PowerPoint 추출 오류: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _optimize_image(self, input_path: Path, output_path: Path) -> bool:
        """이미지 최적화 (크기 조정 + 압축)"""
        try:
            img = Image.open(input_path)
            
            # 최대 크기 제한
            width, height = img.size
            max_dim = self.MAX_DIMENSION
            
            if width > max_dim or height > max_dim:
                # 비율 유지하며 축소
                ratio = min(max_dim / width, max_dim / height)
                new_width = int(width * ratio)
                new_height = int(height * ratio)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # PNG 저장 (최적화)
            img.save(
                output_path,
                "PNG",
                compress_level=self.PNG_COMPRESSION,
                optimize=self.PNG_OPTIMIZE
            )
            
            return True
            
        except Exception as e:
            logger.error(f"      이미지 최적화 오류: {e}")
            return False
    
    def check_existing_images(self, scene_count: int) -> dict:
        """기존 이미지 확인"""
        existing = {}
        
        logger.info(f"\n📋 기존 이미지 확인:")
        
        for scene_num in range(1, scene_count + 1):
            image_path = self.output_dir / f"scene_{scene_num:02d}.png"
            exists = image_path.exists()
            existing[scene_num] = exists
            
            if exists:
                file_size_mb = image_path.stat().st_size / (1024 * 1024)
                try:
                    img = Image.open(image_path)
                    width, height = img.size
                    logger.info(f"  Scene {scene_num}: ✅ ({width}x{height}, {file_size_mb:.1f}MB)")
                except:
                    logger.info(f"  Scene {scene_num}: ✅ ({file_size_mb:.1f}MB)")
            else:
                logger.info(f"  Scene {scene_num}: ❌")
        
        existing_count = sum(1 for v in existing.values() if v)
        logger.info(f"\n📊 요약: {existing_count}/{scene_count}개 존재")
        
        return existing


def extract_shorts_images(session_path: Path, scene_count: int, overwrite: bool = False) -> bool:
    """
    외부 호출용 함수
    
    Args:
        session_path: 세션 경로
        scene_count: Scene 개수
        overwrite: 덮어쓰기 여부
        
    Returns:
        성공 여부
    """
    extractor = ShortsImageExtractor(session_path)
    return extractor.extract_all(scene_count, overwrite)


if __name__ == "__main__":
    import sys
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(message)s'
    )
    
    if len(sys.argv) < 2:
        print("사용법: python image_extractor.py <session_path> [scene_count]")
        print("예: python image_extractor.py 'data/251115 japanfood' 3")
        sys.exit(1)
    
    session_path = Path(sys.argv[1])
    scene_count = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    
    if not session_path.exists():
        logger.error(f"❌ 세션 경로 없음: {session_path}")
        sys.exit(1)
    
    success = extract_shorts_images(session_path, scene_count, overwrite=False)
    
    sys.exit(0 if success else 1)