"""
PowerPoint 썸네일 추출 모듈 (영어 단일 썸네일 버전)
- YouTube 썸네일 최적 해상도: 2560x1440 (1440p)
- 첫 번째 슬라이드만 추출
- 고품질 JPEG 압축 및 선명도 향상
"""

import os
import sys
import platform
import time
from pathlib import Path
import logging
from typing import Optional
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageFont
import shutil
from colorama import Fore, Style, init

# 컬러 출력 초기화
init(autoreset=True)

# 로깅 설정
log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'thumbnail.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class PowerPointThumbnailExtractor:
    """YouTube 고화질 최적화 PowerPoint 썸네일 추출 클래스 (단일 썸네일)"""
    
    # YouTube 썸네일 최적 설정
    YOUTUBE_OPTIMAL_SIZE = (2560, 1440)    # 1440p (YouTube 최고 화질)
    YOUTUBE_FALLBACK_SIZE = (1920, 1080)   # 1080p (폴백)
    YOUTUBE_MIN_SIZE = (1280, 720)         # 720p (최소 권장)
    
    def __init__(self, session_path: Path):
        """
        초기화
        
        Args:
            session_path: 세션 데이터 경로
        """
        self.session_path = Path(session_path)
        self.pptx_path = self.session_path / "thumbnail.pptx"
        self.temp_dir = self.session_path / "temp_thumbnails"
        
        # 환경 확인
        self.is_windows = platform.system() == 'Windows'
        self.powerpoint_available = False
        
        # Windows에서 PowerPoint COM 확인
        if self.is_windows:
            try:
                import win32com.client
                self.powerpoint_available = True
                logger.info(f"{Fore.GREEN}✓ Windows PowerPoint COM 사용 가능")
            except ImportError:
                logger.warning(f"{Fore.YELLOW}⚠ pywin32가 설치되지 않았습니다.")
                logger.info(f"{Fore.YELLOW}설치: pip install pywin32")
        
        # python-pptx 확인
        self.python_pptx_available = False
        try:
            from pptx import Presentation
            self.python_pptx_available = True
            logger.info(f"{Fore.GREEN}✓ python-pptx 사용 가능")
        except ImportError:
            logger.warning(f"{Fore.YELLOW}⚠ python-pptx가 설치되지 않았습니다.")
            logger.info(f"{Fore.YELLOW}설치: pip install python-pptx")
    
    def check_existing_thumbnail(self) -> bool:
        """기존 썸네일 상태 확인"""
        thumbnail_path = self.session_path / "thumbnail.jpg"
        
        if thumbnail_path.exists():
            file_size_kb = thumbnail_path.stat().st_size / 1024
            
            try:
                img = Image.open(thumbnail_path)
                width, height = img.size
                quality_indicator = self._get_quality_indicator(width, height)
                logger.info(f"\n{Fore.CYAN}🖼️ 기존 썸네일 발견:")
                logger.info(f"  크기: {file_size_kb:.1f} KB")
                logger.info(f"  해상도: {width}x{height} {quality_indicator}")
                return True
            except Exception as e:
                logger.info(f"  썸네일 오류: {e}")
                return False
        else:
            logger.info(f"\n{Fore.CYAN}🖼️ 썸네일 없음")
            return False
    
    def _get_quality_indicator(self, width: int, height: int) -> str:
        """해상도에 따른 품질 표시기"""
        if width >= 2560 and height >= 1440:
            return f"{Fore.GREEN}[1440p+]"
        elif width >= 1920 and height >= 1080:
            return f"{Fore.YELLOW}[1080p]"
        elif width >= 1280 and height >= 720:
            return f"{Fore.YELLOW}[720p]"
        else:
            return f"{Fore.RED}[저화질]"
    
    def should_extract_thumbnail(self, overwrite: Optional[bool] = None) -> bool:
        """썸네일 추출 여부 결정"""
        exists = self.check_existing_thumbnail()
        
        if exists:
            if overwrite is None:
                print(f"\n{Fore.YELLOW}⚠️  썸네일이 이미 존재합니다")
                print("선택:")
                print("  1. 기존 썸네일 사용 (기본)")
                print("  2. 고화질로 다시 생성 (덮어쓰기)")
                print("  3. 건너뛰기")
                response = input("선택 (1-3, Enter=1): ").strip()
                
                if response == "2":
                    return True
                elif response == "3":
                    return False
                else:
                    return False
            
            if overwrite:
                logger.info(f"{Fore.CYAN}🔄 썸네일을 고화질로 다시 생성합니다.")
                return True
            else:
                logger.info(f"{Fore.YELLOW}⏭️  기존 썸네일을 사용합니다.")
                return False
        else:
            logger.info(f"{Fore.CYAN}🆕 썸네일이 없습니다. 고화질로 새로 생성합니다.")
            return True
    
    def extract_thumbnail_windows(self) -> bool:
        """
        Windows PowerPoint COM 방법으로 썸네일 추출
        
        Returns:
            성공 여부
        """
        import win32com.client
        import pythoncom
        
        powerpoint = None
        presentation = None
        
        try:
            # COM 초기화
            pythoncom.CoInitialize()
            
            logger.info(f"{Fore.CYAN}🚀 PowerPoint 시작 중...")
            
            # PowerPoint 시작
            try:
                powerpoint = win32com.client.DispatchEx("PowerPoint.Application")
                logger.info(f"{Fore.GREEN}✓ PowerPoint 시작 성공")
            except Exception as e:
                logger.error(f"PowerPoint 시작 실패: {e}")
                return False
            
            # PowerPoint 설정
            try:
                powerpoint.Visible = True
                time.sleep(1)
            except Exception as e:
                logger.warning(f"Visible 설정 실패 (계속 진행): {e}")
            
            # 프레젠테이션 열기
            pptx_absolute = str(self.pptx_path.absolute()).replace('/', '\\')
            logger.info(f"📂 파일 열기: {pptx_absolute}")
            
            try:
                presentation = powerpoint.Presentations.Open(
                    pptx_absolute,
                    ReadOnly=True,
                    Untitled=False,
                    WithWindow=True
                )
                logger.info(f"{Fore.GREEN}✓ 프레젠테이션 열기 성공")
            except Exception as e:
                logger.error(f"프레젠테이션 열기 실패: {e}")
                return False
            
            slide_count = presentation.Slides.Count
            logger.info(f"📊 슬라이드 수: {slide_count}")
            
            if slide_count < 1:
                logger.error("슬라이드가 없습니다")
                return False
            
            # 임시 디렉토리 생성
            self.temp_dir.mkdir(exist_ok=True)
            
            # 첫 번째 슬라이드 추출
            temp_path = self.temp_dir / "slide_01.jpg"
            
            try:
                logger.info(f"  📸 첫 번째 슬라이드 고화질 추출 중...")
                
                slide = presentation.Slides(1)
                
                # YouTube 최적 해상도: 2560x1440 (1440p)
                width, height = self.YOUTUBE_OPTIMAL_SIZE
                
                # 고해상도 JPG로 내보내기
                export_path = str(temp_path.absolute()).replace('/', '\\')
                slide.Export(export_path, "JPG", width, height)
                
                # 파일 생성 확인
                time.sleep(0.5)
                
                if temp_path.exists():
                    file_size_kb = temp_path.stat().st_size / 1024
                    quality_indicator = self._get_quality_indicator(width, height)
                    logger.info(f"    {Fore.GREEN}✓ 추출 성공 ({file_size_kb:.1f} KB, {width}x{height} {quality_indicator})")
                else:
                    logger.warning(f"    {Fore.YELLOW}⚠ 파일이 생성되지 않았습니다")
                    return False
                    
            except Exception as e:
                logger.warning(f"    {Fore.YELLOW}⚠ 슬라이드 추출 중 오류: {e}")
                return False
            
            # 프레젠테이션 닫기
            if presentation:
                try:
                    presentation.Close()
                except:
                    pass
            
            # PowerPoint 종료
            if powerpoint:
                try:
                    powerpoint.Quit()
                except:
                    pass
            
            # 썸네일 최종 처리
            if temp_path.exists():
                success = self._process_and_save_thumbnail(temp_path)
                
                # 임시 파일 정리
                shutil.rmtree(self.temp_dir, ignore_errors=True)
                
                return success
            
            return False
            
        except Exception as e:
            logger.error(f"{Fore.RED}✗ Windows COM 방법 실패: {e}")
            import traceback
            traceback.print_exc()
            return False
            
        finally:
            # 정리
            try:
                if presentation:
                    presentation.Close()
                if powerpoint:
                    powerpoint.Quit()
            except:
                pass
            
            # COM 정리
            try:
                pythoncom.CoUninitialize()
            except:
                pass
    
    def extract_thumbnail_python_pptx(self) -> bool:
        """
        python-pptx를 사용한 썸네일 추출
        
        Returns:
            성공 여부
        """
        try:
            from pptx import Presentation
            from pptx.enum.shapes import MSO_SHAPE_TYPE
            
            logger.info(f"{Fore.CYAN}🐍 python-pptx로 고화질 썸네일 추출 시도...")
            
            # 프레젠테이션 열기
            prs = Presentation(str(self.pptx_path))
            logger.info(f"{Fore.GREEN}✓ 프레젠테이션 열기 성공")
            logger.info(f"📊 슬라이드 수: {len(prs.slides)}")
            
            if len(prs.slides) < 1:
                logger.error("슬라이드가 없습니다")
                return False
            
            # 첫 번째 슬라이드
            slide = prs.slides[0]
            logger.info(f"  📸 첫 번째 슬라이드 처리 중...")
            
            # 슬라이드에서 이미지 찾기
            for shape in slide.shapes:
                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    # 이미지 추출
                    image = shape.image
                    image_bytes = image.blob
                    
                    # PIL로 변환
                    from io import BytesIO
                    img = Image.open(BytesIO(image_bytes))
                    
                    # 임시 파일에 저장
                    temp_path = self.temp_dir / "slide_01.jpg"
                    self.temp_dir.mkdir(exist_ok=True)
                    
                    # RGB로 변환
                    if img.mode in ('RGBA', 'LA'):
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                        img = background
                    elif img.mode not in ('RGB',):
                        img = img.convert('RGB')
                    
                    # 고해상도로 저장
                    img.save(temp_path, "JPEG", quality=98, optimize=False, subsampling=0)
                    
                    # 최종 처리
                    success = self._process_and_save_thumbnail(temp_path)
                    
                    # 임시 파일 정리
                    shutil.rmtree(self.temp_dir, ignore_errors=True)
                    
                    if success:
                        logger.info(f"    {Fore.GREEN}✓ 성공")
                        return True
                    
                    break
            
            # 이미지가 없으면 기본 썸네일 생성
            logger.info(f"    {Fore.YELLOW}⚠ 이미지 없음, 고화질 기본 썸네일 생성")
            return self.create_default_thumbnail()
            
        except ImportError:
            logger.error(f"{Fore.RED}✗ python-pptx가 설치되지 않았습니다")
            return False
        except Exception as e:
            logger.error(f"{Fore.RED}✗ python-pptx 방법 실패: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _process_and_save_thumbnail(self, temp_path: Path) -> bool:
        """
        썸네일 이미지 처리 및 저장
        
        Args:
            temp_path: 임시 파일 경로
            
        Returns:
            성공 여부
        """
        try:
            # PIL로 이미지 열기
            img = Image.open(temp_path)
            original_size = img.size
            
            # RGB로 변환
            if img.mode in ('RGBA', 'LA'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background
            elif img.mode not in ('RGB',):
                img = img.convert('RGB')
            
            # YouTube 썸네일 최적 해상도로 조정
            target_size = self.YOUTUBE_OPTIMAL_SIZE  # 2560x1440
            
            # 원본이 목표 해상도와 다르면 고품질 리샘플링으로 조정
            if img.size != target_size:
                img_ratio = img.width / img.height
                target_ratio = target_size[0] / target_size[1]
                
                if img_ratio > target_ratio:
                    # 이미지가 더 넓음 - 높이 기준으로 스케일링 후 가로 크롭
                    new_height = target_size[1]
                    new_width = int(new_height * img_ratio)
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                    
                    # 가운데에서 크롭
                    left = (new_width - target_size[0]) // 2
                    img = img.crop((left, 0, left + target_size[0], target_size[1]))
                else:
                    # 이미지가 더 높음 - 너비 기준으로 스케일링 후 세로 크롭
                    new_width = target_size[0]
                    new_height = int(new_width / img_ratio)
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                    
                    # 가운데에서 크롭
                    top = (new_height - target_size[1]) // 2
                    img = img.crop((0, top, target_size[0], top + target_size[1]))
            
            # 이미지 품질 향상
            img = self._enhance_image_quality(img)
            
            # 최종 저장 경로
            target_path = self.session_path / "thumbnail.jpg"
            
            # YouTube 썸네일 최적 설정으로 저장
            img.save(
                target_path, 
                "JPEG", 
                quality=95,
                optimize=True,
                subsampling=0,
                progressive=True
            )
            
            # 파일 정보
            file_size_kb = target_path.stat().st_size / 1024
            final_img = Image.open(target_path)
            width, height = final_img.size
            quality_indicator = self._get_quality_indicator(width, height)
            
            logger.info(f"      💾 thumbnail.jpg 저장 완료")
            logger.info(f"         크기: {file_size_kb:.1f} KB")
            logger.info(f"         해상도: {width}x{height} {quality_indicator}")
            logger.info(f"         원본: {original_size[0]}x{original_size[1]} → 최종: {width}x{height}")
            
            return True
            
        except Exception as e:
            logger.error(f"      {Fore.RED}✗ 썸네일 처리 실패: {e}")
            return False
    
    def _enhance_image_quality(self, img: Image.Image) -> Image.Image:
        """
        이미지 품질 향상 처리
        
        Args:
            img: 원본 이미지
            
        Returns:
            향상된 이미지
        """
        try:
            # 1. 선명도 향상
            img = img.filter(ImageFilter.UnsharpMask(radius=1.0, percent=120, threshold=3))
            
            # 2. 대비 향상
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.1)
            
            # 3. 채도 향상
            enhancer = ImageEnhance.Color(img)
            img = enhancer.enhance(1.05)
            
            # 4. 밝기 조정
            enhancer = ImageEnhance.Brightness(img)
            img = enhancer.enhance(1.02)
            
            return img
            
        except Exception as e:
            logger.warning(f"이미지 품질 향상 중 오류 (원본 사용): {e}")
            return img
    
    def create_default_thumbnail(self) -> bool:
        """
        고화질 기본 썸네일 생성
        
        Returns:
            성공 여부
        """
        try:
            logger.info(f"      🎨 고화질 기본 썸네일 생성")
            
            # YouTube 최적 해상도로 이미지 생성
            width, height = self.YOUTUBE_OPTIMAL_SIZE
            img = Image.new('RGB', (width, height), color=(25, 25, 35))
            
            # 텍스트 추가
            draw = ImageDraw.Draw(img)
            
            title_text = '5-Min English'
            
            # 고해상도에 맞는 폰트 크기
            try:
                font_size = int(height * 0.12)
                small_font_size = int(height * 0.04)
                
                # 시스템 폰트 시도
                font_paths = [
                    "C:/Windows/Fonts/arial.ttf",
                    "/System/Library/Fonts/Helvetica.ttc",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
                ]
                
                font = None
                for font_path in font_paths:
                    if Path(font_path).exists():
                        try:
                            font = ImageFont.truetype(font_path, font_size)
                            small_font = ImageFont.truetype(font_path, small_font_size)
                            break
                        except:
                            continue
                
                if font is None:
                    font = ImageFont.load_default()
                    small_font = font
                    
            except Exception as e:
                logger.warning(f"폰트 로드 실패: {e}")
                font = ImageFont.load_default()
                small_font = font
            
            # 텍스트 중앙 배치
            text_bbox = draw.textbbox((0, 0), title_text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            
            x = (width - text_width) // 2
            y = (height - text_height) // 2
            
            # 그림자 효과
            shadow_offset = max(3, width // 800)
            for offset in range(shadow_offset, 0, -1):
                draw.text((x + offset, y + offset), title_text, fill=(0, 0, 0), font=font)
            
            # 메인 텍스트
            draw.text((x, y), title_text, fill=(255, 255, 255), font=font)
            
            # 부제목
            subtitle = "High Quality Thumbnail"
            subtitle_y = height - (small_font_size * 2)
            draw.text((width // 20, subtitle_y), subtitle, fill=(180, 180, 180), font=small_font)
            
            # 고화질로 저장
            target_path = self.session_path / "thumbnail.jpg"
            img.save(
                target_path, 
                "JPEG", 
                quality=95, 
                optimize=True, 
                subsampling=0,
                progressive=True
            )
            
            file_size_kb = target_path.stat().st_size / 1024
            quality_indicator = self._get_quality_indicator(width, height)
            logger.info(f"      💾 thumbnail.jpg 생성 ({file_size_kb:.1f} KB, {width}x{height} {quality_indicator})")
            
            return True
            
        except Exception as e:
            logger.error(f"      {Fore.RED}✗ 기본 썸네일 생성 실패: {e}")
            return False
    
    def extract(self, overwrite: Optional[bool] = None) -> bool:
        """
        썸네일 추출 실행
        
        Args:
            overwrite: 덮어쓰기 여부 (None이면 대화형)
        
        Returns:
            성공 여부
        """
        # PowerPoint 파일 확인
        if not self.pptx_path.exists():
            logger.warning(f"{Fore.YELLOW}⚠ PowerPoint 파일이 없습니다: {self.pptx_path}")
            logger.info(f"{Fore.YELLOW}🎨 고화질 기본 썸네일을 생성합니다...")
            return self.create_default_thumbnail()
        
        logger.info(f"\n{Fore.CYAN}{'='*60}")
        logger.info(f"{Fore.CYAN}🖼️ YouTube 고화질 PowerPoint 썸네일 추출")
        logger.info(f"{Fore.CYAN}파일: {self.pptx_path.name}")
        logger.info(f"{Fore.CYAN}목표 해상도: {self.YOUTUBE_OPTIMAL_SIZE[0]}x{self.YOUTUBE_OPTIMAL_SIZE[1]} (1440p)")
        logger.info(f"{Fore.CYAN}{'='*60}\n")
        
        # 추출 여부 확인
        if not self.should_extract_thumbnail(overwrite):
            logger.info(f"{Fore.YELLOW}⏭️ 썸네일 추출을 건너뜁니다.")
            return True
        
        # 추출 방법 시도 순서
        extraction_methods = []
        
        # Windows에서는 COM 우선 (최고 화질)
        if self.is_windows and self.powerpoint_available:
            extraction_methods.append(("Windows COM (최고화질)", self.extract_thumbnail_windows))
        
        # python-pptx 방법
        if self.python_pptx_available:
            extraction_methods.append(("python-pptx (고화질)", self.extract_thumbnail_python_pptx))
        
        # 기본 썸네일 방법
        extraction_methods.append(("고화질 기본 썸네일", self.create_default_thumbnail))
        
        # 각 방법 순차적으로 시도
        for method_name, method_func in extraction_methods:
            logger.info(f"\n{Fore.CYAN}🔄 {method_name} 방법 시도 중...")
            
            try:
                success = method_func()
                
                if success:
                    logger.info(f"{Fore.GREEN}✓ {method_name} 방법 성공!")
                    return True
                else:
                    logger.warning(f"{Fore.YELLOW}⚠ {method_name} 방법 실패")
                    
            except Exception as e:
                logger.error(f"{Fore.RED}✗ {method_name} 방법 오류: {e}")
                continue
        
        logger.error(f"{Fore.RED}✗ 모든 추출 방법이 실패했습니다")
        return False


def extract_thumbnail_for_session(session_path: Path, overwrite: Optional[bool] = None) -> bool:
    """
    특정 세션의 고화질 썸네일 추출 (외부 호출용)
    
    Args:
        session_path: 세션 경로
        overwrite: 덮어쓰기 여부
        
    Returns:
        성공 여부
    """
    extractor = PowerPointThumbnailExtractor(session_path)
    return extractor.extract(overwrite=overwrite)


def main():
    """메인 실행 함수"""
    import sys
    
    # 세션 경로 설정
    if len(sys.argv) > 1:
        session_name = sys.argv[1]
    else:
        # 가장 최근 세션 찾기
        data_path = Path("data")
        if data_path.exists():
            sessions = sorted([d for d in data_path.iterdir() if d.is_dir() and d.name != '.gitkeep'])
            if sessions:
                session_name = sessions[-1].name
                logger.info(f"최근 세션 사용: {session_name}")
            else:
                logger.error("세션을 찾을 수 없습니다.")
                return
        else:
            logger.error("data 폴더가 없습니다.")
            return
    
    session_path = Path("data") / session_name
    
    if not session_path.exists():
        logger.error(f"세션 경로가 없습니다: {session_path}")
        return
    
    # 고화질 썸네일 추출
    extractor = PowerPointThumbnailExtractor(session_path)
    success = extractor.extract()
    
    if success:
        logger.info(f"\n{Fore.GREEN}🎉 YouTube 고화질 썸네일 추출 완료!")
        logger.info(f"🎯 최적 해상도: {extractor.YOUTUBE_OPTIMAL_SIZE[0]}x{extractor.YOUTUBE_OPTIMAL_SIZE[1]} (1440p)")
    else:
        logger.error(f"\n{Fore.RED}❌ 썸네일 추출 실패")


if __name__ == "__main__":
    main()