"""Generate AgriPulse Complete Hardware Wiring, Component Visuals, and System Flow PDF.

Run: .venv/Scripts/python.exe scripts/generate_hardware_wiring_report.py
Output: reports/AgriPulse_Hardware_Wiring_and_Flow_Report.pdf
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_PDF = ROOT / "reports" / "AgriPulse_Hardware_Wiring_and_Flow_Report.pdf"
SCRATCH_DIR = ROOT / "reports" / "_assets"
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

KIT_IMG_PATH = Path(
    r"C:\Users\abdol\.gemini\antigravity\brain\4cdfce73-626c-4a46-b45b-7be20b7c0e79\agripulse_components_kit_1796084306384.jpg"
)
WIRING_IMG_PATH = SCRATCH_DIR / "wiring_schematic_full.png"
FLOW_IMG_PATH = SCRATCH_DIR / "system_data_flow.png"


def get_font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\calibrib.ttf" if bold else r"C:\Windows\Fonts\calibri.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def draw_rounded_box(draw, xy, fill, outline, radius=16, width=3):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_ortho_wire(draw, points, color, width=5, label=None, label_pos=None):
    draw.line(points, fill=color, width=width, joint="curve")
    for px, py in (points[0], points[-1]):
        r = width + 2
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color, outline="#FFFFFF", width=2)
    if label and label_pos:
        f = get_font(18, bold=True)
        bbox = draw.textbbox((0, 0), label, font=f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx, ly = label_pos
        draw.rectangle([lx - 4, ly - 2, lx + tw + 6, ly + th + 4], fill="#FFFFFF", outline=color, width=1)
        draw.text((lx, ly), label, fill=color, font=f)


def generate_wiring_diagram():
    W, H = 2200, 1450
    img = Image.new("RGB", (W, H), "#F8F9F5")
    d = ImageDraw.Draw(img)

    f_title = get_font(34, bold=True)
    f_sub = get_font(20, bold=False)
    f_hdr = get_font(22, bold=True)
    f_pin = get_font(18, bold=True)
    f_txt = get_font(18, bold=False)

    # Header bar
    d.rectangle([0, 0, W, 95], fill="#173F35")
    d.text((40, 18), "AgriPulse Complete Hardware Wiring Blueprint (Pump + Field Sensors)", fill="#C7F36B", font=f_title)
    d.text((40, 60), "Color-Coded Pinout:  Orange=12V  |  Red=5V  |  Amber=3.3V  |  Black=GND  |  Blue=I2C (SDA/SCL)  |  Purple=Analog  |  Green=Digital", fill="#FFFFFF", font=f_sub)

    # 1. Power Section (Top Left)
    draw_rounded_box(d, [40, 130, 420, 320], "#FFF7ED", "#EA580C")
    d.text((60, 145), "S-60-12 Power (12V 5A)", fill="#9A3412", font=f_hdr)
    d.text((60, 185), "AC 220V Wall Input -> DC 12V Out", fill="#431407", font=f_txt)
    d.text((60, 230), "+12V Terminal (400, 240)", fill="#C2410C", font=f_pin)
    d.text((60, 275), "GND Terminal  (400, 285)", fill="#111827", font=f_pin)

    draw_rounded_box(d, [480, 130, 860, 340], "#EFF6FF", "#2563EB")
    d.text((500, 145), "LM2596 Buck Converter", fill="#1E40AF", font=f_hdr)
    d.text((500, 180), "* Set OUT+ = 5.0V BEFORE ESP32!", fill="#DC2626", font=f_pin)
    d.text((500, 225), "IN+ (480,240)       OUT+ 5V (860,240)", fill="#1E3A8A", font=f_pin)
    d.text((500, 275), "IN- (480,285)       OUT- GND(860,285)", fill="#111827", font=f_pin)

    # 2. Pump & Current Sensor (Top Right)
    draw_rounded_box(d, [1460, 130, 1830, 320], "#ECFEFF", "#0891B2")
    d.text((1480, 142), "ACS712 20A Current", fill="#155E75", font=f_hdr)
    d.text((1480, 182), "IP+ (In)  [Series 12V]", fill="#C2410C", font=f_pin)
    d.text((1480, 214), "IP- (Out) [To Pump +]", fill="#C2410C", font=f_pin)
    d.text((1480, 250), "VCC=5V | GND | OUT -> A0", fill="#7E22CE", font=f_pin)

    draw_rounded_box(d, [1900, 130, 2160, 320], "#F3F4F6", "#374151")
    d.text((1920, 145), "AD20P Pump 12V", fill="#111827", font=f_hdr)
    d.text((1920, 195), "+12V Red", fill="#C2410C", font=f_pin)
    d.text((1920, 245), "GND Black", fill="#111827", font=f_pin)

    # Power wires
    draw_ortho_wire(d, [(420, 240), (480, 240)], "#EA580C", 7, "12V", (425, 198))
    draw_ortho_wire(d, [(420, 240), (450, 240), (450, 110), (1440, 110), (1440, 200), (1460, 200)], "#EA580C", 7, "12V Pump Feed", (890, 96))
    draw_ortho_wire(d, [(1830, 200), (1900, 200)], "#EA580C", 7)
    draw_ortho_wire(d, [(420, 285), (480, 285)], "#111827", 6)
    draw_ortho_wire(d, [(860, 285), (900, 285), (900, 338), (1870, 338), (1870, 260), (1900, 260)], "#111827", 6, "Common Star GND Rail", (1120, 322))

    # 3. Centerpiece: ESP32 30-Pin DevKit
    draw_rounded_box(d, [880, 430, 1360, 1080], "#111827", "#173F35", radius=20, width=5)
    d.text((970, 450), "ESP32 DevKit V1 (30-Pin)", fill="#C7F36B", font=f_hdr)
    d.text((1000, 482), "Wi-Fi Dual-Core 240MHz", fill="#9CA3AF", font=f_sub)

    # Left Pins on ESP32
    left_pins = [
        ("VIN (5V In)", 560, "#DC2626"),
        ("GND", 620, "#9CA3AF"),
        ("GPIO 34 (Input)", 710, "#16A34A"),
        ("GPIO 32 (Digital)", 810, "#16A34A"),
    ]
    for pname, py, pcol in left_pins:
        d.ellipse([870, py - 9, 890, py + 9], fill=pcol, outline="#FFFFFF", width=2)
        d.text((902, py - 12), pname, fill="#F9FAFB", font=f_pin)

    # Right Pins on ESP32
    right_pins = [
        ("3V3 (3.3V Out)", 560, "#D97706"),
        ("GND", 620, "#9CA3AF"),
        ("GPIO 21 (I2C SDA)", 710, "#2563EB"),
        ("GPIO 22 (I2C SCL)", 790, "#0284C7"),
        ("GPIO 4  (1-Wire)", 890, "#16A34A"),
    ]
    for pname, py, pcol in right_pins:
        d.ellipse([1350, py - 9, 1370, py + 9], fill=pcol, outline="#FFFFFF", width=2)
        d.text((1165, py - 12), pname, fill="#F9FAFB", font=f_pin)

    # 5V rail from LM2596 OUT+ to ESP32 VIN & ACS712 & Flow
    draw_ortho_wire(d, [(860, 240), (920, 240), (920, 370), (790, 370), (790, 560), (880, 560)], "#DC2626", 6, "5V Rail", (800, 345))
    draw_ortho_wire(d, [(920, 370), (1560, 370), (1560, 330)], "#DC2626", 5)

    # 4. Left Side: YF-S201 Flow + Field Sensors + ADS1115
    # ADS1115 (Bottom-Left-Center)
    draw_rounded_box(d, [420, 960, 800, 1380], "#F5F3FF", "#7C3AED")
    d.text((445, 978), "ADS1115 16-Bit I2C ADC", fill="#5B21B6", font=f_hdr)
    d.text((445, 1012), "Address: 0x48 (ADDR -> GND)", fill="#6D28D9", font=f_sub)
    d.text((445, 1060), "VDD=3.3V | GND=GND", fill="#374151", font=f_pin)
    d.text((445, 1105), "SDA / SCL -> GPIO 21 / 22", fill="#2563EB", font=f_pin)
    d.text((445, 1160), "A0 <- ACS712 OUT (Pump Amps)", fill="#7E22CE", font=f_pin)
    d.text((445, 1210), "A1 <- Capacitive Soil Moisture", fill="#7E22CE", font=f_pin)
    d.text((445, 1260), "A2 <- Raindrop Sensor AO", fill="#7E22CE", font=f_pin)
    d.text((445, 1310), "A3 <- Spare (Future Sensor)", fill="#6B7280", font=f_txt)

    # ACS712 OUT -> ADS1115 A0
    draw_ortho_wire(d, [(1645, 330), (1645, 395), (835, 395), (835, 1170), (800, 1170)], "#7E22CE", 4, "ACS_OUT -> A0", (1120, 398))

    # Field Sensors on Left
    draw_rounded_box(d, [40, 420, 420, 620], "#ECFDF5", "#059669")
    d.text((60, 435), "YF-S201B Flow (sensor_28)", fill="#065F46", font=f_hdr)
    d.text((60, 475), "Red=5V  |  Black=GND", fill="#374151", font=f_pin)
    d.text((60, 515), "Yellow Pulse -> 10k/10k Divider", fill="#16A34A", font=f_pin)
    d.text((60, 555), "(Drops 5V safely to 2.5V!)", fill="#DC2626", font=f_sub)
    draw_ortho_wire(d, [(420, 525), (610, 525), (610, 710), (880, 710)], "#16A34A", 4, "10k:10k Divider -> GPIO34", (485, 680))

    draw_rounded_box(d, [40, 670, 420, 860], "#ECFDF5", "#059669")
    d.text((60, 685), "DHT22 Air Temp & Humid", fill="#065F46", font=f_hdr)
    d.text((60, 730), "VCC=3.3V | GND=GND", fill="#374151", font=f_pin)
    d.text((60, 775), "DATA -> ESP32 GPIO 32", fill="#16A34A", font=f_pin)
    draw_ortho_wire(d, [(420, 785), (720, 785), (720, 810), (880, 810)], "#16A34A", 4, "DHT22 -> GPIO32", (490, 815))

    draw_rounded_box(d, [40, 920, 360, 1130], "#FEFCE8", "#CA8A04")
    d.text((60, 935), "Capacitive Soil v1.2", fill="#854D0E", font=f_hdr)
    d.text((60, 980), "VCC=3.3V | GND=GND", fill="#374151", font=f_pin)
    d.text((60, 1025), "AOUT -> ADS1115 A1", fill="#7E22CE", font=f_pin)
    draw_ortho_wire(d, [(360, 1035), (390, 1035), (390, 1220), (420, 1220)], "#7E22CE", 4)

    draw_rounded_box(d, [40, 1180, 360, 1380], "#EFF6FF", "#0284C7")
    d.text((60, 1195), "Raindrop Sensor Module", fill="#075985", font=f_hdr)
    d.text((60, 1240), "VCC=3.3V | GND=GND", fill="#374151", font=f_pin)
    d.text((60, 1285), "AO -> ADS1115 A2", fill="#7E22CE", font=f_pin)
    draw_ortho_wire(d, [(360, 1295), (390, 1295), (390, 1270), (420, 1270)], "#7E22CE", 4)

    # 5. Right Side: 2x ADXL345 Vibration + DS18B20 Temp
    draw_rounded_box(d, [1600, 450, 2140, 680], "#EFF6FF", "#2563EB")
    d.text((1625, 468), "ADXL345 #1: Motor Bearing (sensor_00)", fill="#1E40AF", font=f_hdr)
    d.text((1625, 510), "VCC -> 3.3V   |   GND -> GND", fill="#374151", font=f_pin)
    d.text((1625, 550), "SDO -> GND (Sets I2C Addr: 0x53)", fill="#DC2626", font=f_pin)
    d.text((1625, 595), "SDA -> GPIO 21  |  SCL -> GPIO 22", fill="#2563EB", font=f_pin)

    draw_rounded_box(d, [1600, 720, 2140, 950], "#EFF6FF", "#0284C7")
    d.text((1625, 738), "ADXL345 #2: Coupling Guard (sensor_13)", fill="#075985", font=f_hdr)
    d.text((1625, 780), "VCC -> 3.3V   |   GND -> GND", fill="#374151", font=f_pin)
    d.text((1625, 820), "SDO -> 3.3V (Sets I2C Addr: 0x1D)", fill="#DC2626", font=f_pin)
    d.text((1625, 865), "SDA -> GPIO 21  |  SCL -> GPIO 22", fill="#2563EB", font=f_pin)

    draw_rounded_box(d, [1600, 1000, 2140, 1260], "#ECFDF5", "#16A34A")
    d.text((1625, 1018), "DS18B20 Bearing Temp (sensor_40)", fill="#065F46", font=f_hdr)
    d.text((1625, 1060), "Red=3.3V   |   Black=GND", fill="#374151", font=f_pin)
    d.text((1625, 1105), "Yellow DATA -> ESP32 GPIO 4", fill="#16A34A", font=f_pin)
    d.text((1625, 1150), "* MANDATORY 4.7k Resistor:", fill="#DC2626", font=f_pin)
    d.text((1625, 1185), "  Connected between GPIO 4 and 3.3V!", fill="#DC2626", font=f_sub)

    # I2C Bus Wires (GPIO 21 SDA & GPIO 22 SCL -> ADS1115 + ADXL #1 + ADXL #2)
    draw_ortho_wire(d, [(1360, 710), (1530, 710), (1530, 605), (1600, 605)], "#2563EB", 5, "I2C SDA (GPIO21)", (1368, 678))
    draw_ortho_wire(d, [(1530, 710), (1530, 875), (1600, 875)], "#2563EB", 5)
    draw_ortho_wire(d, [(1530, 710), (1530, 1125), (800, 1125)], "#2563EB", 5)

    draw_ortho_wire(d, [(1360, 790), (1555, 790), (1555, 635), (1600, 635)], "#0284C7", 5, "I2C SCL (GPIO22)", (1368, 758))
    draw_ortho_wire(d, [(1555, 790), (1555, 905), (1600, 905)], "#0284C7", 5)
    draw_ortho_wire(d, [(1555, 905), (1555, 1150), (800, 1150)], "#0284C7", 5)

    # DS18B20 Wire
    draw_ortho_wire(d, [(1360, 890), (1440, 890), (1440, 1115), (1600, 1115)], "#16A34A", 5, "1-Wire + 4.7k", (1375, 910))

    # 3.3V Rail from ESP32
    draw_ortho_wire(d, [(1360, 560), (1578, 560), (1578, 520), (1600, 520)], "#D97706", 5, "3.3V Bus", (1410, 528))
    draw_ortho_wire(d, [(1578, 560), (1578, 790), (1600, 790)], "#D97706", 5)
    draw_ortho_wire(d, [(1578, 790), (1578, 1070), (1600, 1070)], "#D97706", 5)

    # Footer box on diagram
    draw_rounded_box(d, [880, 1140, 1520, 1380], "#FFFBEB", "#D97706")
    d.text((905, 1160), "ESP32 Wi-Fi Telemetry Payload (Every 5-60 sec)", fill="#92400E", font=f_hdr)
    d.text((905, 1205), "1. Pump Telemetry -> Railway /predict (ML PdM)", fill="#111827", font=f_pin)
    d.text((905, 1245), "   [s00, s04, s05, s11, s13, s28, s40]", fill="#374151", font=f_sub)
    d.text((905, 1290), "2. Field Telemetry -> Railway / Backend Correlator", fill="#111827", font=f_pin)
    d.text((905, 1330), "   [soil_moisture, air_temp, air_humidity, rain]", fill="#374151", font=f_sub)

    img.save(WIRING_IMG_PATH, quality=95)
    print("Saved wiring diagram:", WIRING_IMG_PATH)


def generate_flow_diagram():
    W, H = 2200, 1150
    img = Image.new("RGB", (W, H), "#FFFFFF")
    d = ImageDraw.Draw(img)

    f_title = get_font(34, bold=True)
    f_hdr = get_font(23, bold=True)
    f_sub = get_font(18, bold=False)
    f_pin = get_font(19, bold=True)

    d.rectangle([0, 0, W, 90], fill="#173F35")
    d.text((40, 18), "AgriPulse End-to-End Architecture: ML Predictive Maintenance + CV Crop Diagnosis", fill="#C7F36B", font=f_title)
    d.text((40, 56), "How Hardware Telemetry, Mobile Camera Images, Machine Learning, Computer Vision, and RAG Work Together", fill="#FFFFFF", font=f_sub)

    # Column 1: Physical World (Inputs)
    draw_rounded_box(d, [50, 140, 620, 560], "#EFF6FF", "#2563EB")
    d.text((80, 160), "1A. Pump Station Hardware", fill="#1E40AF", font=f_hdr)
    d.text((80, 210), "Sensors connected to ESP32:", fill="#1F2937", font=f_pin)
    d.text((80, 250), "- 2x ADXL345 (Vib: s00, s13)", fill="#374151", font=f_sub)
    d.text((80, 285), "- ACS712 20A via ADS1115 (s05)", fill="#374151", font=f_sub)
    d.text((80, 320), "- DS18B20 Bearing Temp (s40)", fill="#374151", font=f_sub)
    d.text((80, 355), "- YF-S201B Water Flow (s28)", fill="#374151", font=f_sub)
    d.text((80, 415), "Sends JSON over Wi-Fi HTTPS", fill="#2563EB", font=f_pin)
    d.text((80, 450), "(~0.3 KB packet / minute)", fill="#6B7280", font=f_sub)

    draw_rounded_box(d, [50, 620, 620, 1080], "#ECFDF5", "#059669")
    d.text((80, 640), "1B. Field & Camera Inputs", fill="#065F46", font=f_hdr)
    d.text((80, 690), "Environmental Sensors (ESP32):", fill="#1F2937", font=f_pin)
    d.text((80, 730), "- Capacitive Soil Moisture (A1)", fill="#374151", font=f_sub)
    d.text((80, 765), "- DHT22 Air Temp & Humidity", fill="#374151", font=f_sub)
    d.text((80, 800), "- Raindrop Sensor (A2)", fill="#374151", font=f_sub)
    d.text((80, 860), "Visual Leaf Input (0 EGP!):", fill="#047857", font=f_pin)
    d.text((80, 900), "- Mobile / Laptop Browser Camera", fill="#374151", font=f_sub)
    d.text((80, 935), "  via FieldVisionPage 'Live Camera'", fill="#374151", font=f_sub)
    d.text((80, 985), "Captures crisp JPEG leaf photo", fill="#059669", font=f_pin)

    # Column 2: AI Inference Services (Railway)
    draw_rounded_box(d, [760, 140, 1450, 560], "#FEF2F2", "#DC2626")
    d.text((790, 160), "2A. ML Models (Railway Live)", fill="#991B1B", font=f_hdr)
    d.text((790, 210), "Endpoint: POST /predict", fill="#DC2626", font=f_pin)
    d.text((790, 250), "- ExtraTreesClassifier (Core 7)", fill="#374151", font=f_sub)
    d.text((790, 285), "- 65-min Rolling Z-Score Engine", fill="#374151", font=f_sub)
    d.text((790, 325), "Outputs:", fill="#1F2937", font=f_pin)
    d.text((790, 360), "  1. Health Index % & Risk Score", fill="#374151", font=f_sub)
    d.text((790, 395), "  2. Status: NORMAL/WARN/CRIT", fill="#374151", font=f_sub)
    d.text((790, 430), "  3. Root-Cause Sensor Attribution", fill="#374151", font=f_sub)
    d.text((790, 480), "Triggers Llama-3.3 RAG (/ai/work-order)", fill="#991B1B", font=f_pin)

    draw_rounded_box(d, [760, 620, 1450, 1080], "#FFFBEB", "#D97706")
    d.text((790, 640), "2B. Computer Vision + Correlator", fill="#92400E", font=f_hdr)
    d.text((790, 690), "Endpoint: POST /api/v1/crop-scan", fill="#B45309", font=f_pin)
    d.text((790, 730), "Step 1: YOLOv8 Leaf Detector", fill="#1F2937", font=f_pin)
    d.text((790, 765), "  -> Disease / Wilting + BBox + Conf%", fill="#374151", font=f_sub)
    d.text((790, 820), "Step 2: Root-Cause Decision Tree", fill="#1F2937", font=f_pin)
    d.text((790, 860), "  * Low Flow + Dry Soil + No Rain", fill="#DC2626", font=f_sub)
    d.text((790, 895), "    => PUMP FAULT CAUSED STRESS!", fill="#DC2626", font=f_pin)
    d.text((790, 945), "  * Flow OK + Wet Soil / High Humid", fill="#059669", font=f_sub)
    d.text((790, 980), "    => PEST / FUNGAL DISEASE (Pump OK)", fill="#059669", font=f_pin)

    # Column 3: Unified User Interface (Vercel)
    draw_rounded_box(d, [1600, 260, 2140, 940], "#102D27", "#173F35", radius=24, width=5)
    d.text((1635, 290), "3. AgriPulse Dashboard", fill="#C7F36B", font=f_hdr)
    d.text((1635, 330), "Live on Vercel (agripulse-2026)", fill="#A0ABA4", font=f_sub)

    draw_rounded_box(d, [1635, 390, 2105, 540], "#173F35", "#2D6B5D")
    d.text((1655, 410), "Predictive Intelligence Page", fill="#C7F36B", font=f_pin)
    d.text((1655, 445), "Live Health %, Risk, RUL Curve,", fill="#E5E7EB", font=f_sub)
    d.text((1655, 480), "ISO 10816 Vibration Gauges", fill="#E5E7EB", font=f_sub)

    draw_rounded_box(d, [1635, 570, 2105, 720], "#173F35", "#2D6B5D")
    d.text((1655, 590), "AI RAG Diagnostics & Work Orders", fill="#C7F36B", font=f_pin)
    d.text((1655, 625), "Llama-3.3 Engineering Diagnosis,", fill="#E5E7EB", font=f_sub)
    d.text((1655, 660), "LOTO Safety Steps & Spare Parts", fill="#E5E7EB", font=f_sub)

    draw_rounded_box(d, [1635, 750, 2105, 900], "#173F35", "#2D6B5D")
    d.text((1655, 770), "Field Vision Live Camera Page", fill="#C7F36B", font=f_pin)
    d.text((1655, 805), "Mobile Camera Scan -> BBoxes,", fill="#E5E7EB", font=f_sub)
    d.text((1655, 840), "Pump vs Pest Root Cause Card", fill="#E5E7EB", font=f_sub)

    # Arrows
    draw_ortho_wire(d, [(620, 340), (760, 340)], "#2563EB", 7, "JSON Stream", (635, 305))
    draw_ortho_wire(d, [(620, 760), (690, 760), (690, 460), (760, 460)], "#059669", 5)
    draw_ortho_wire(d, [(620, 910), (760, 910)], "#059669", 7, "Image + Field", (630, 875))
    # Cross correlation arrow from Pump Flow (2A) down to CV Correlator (2B)
    draw_ortho_wire(d, [(1105, 560), (1105, 620)], "#DC2626", 6, "Pump Flow State", (1120, 578))
    # Outputs to UI
    draw_ortho_wire(d, [(1450, 350), (1600, 450)], "#DC2626", 6)
    draw_ortho_wire(d, [(1450, 480), (1600, 640)], "#991B1B", 6)
    draw_ortho_wire(d, [(1450, 840), (1600, 825)], "#D97706", 6)

    img.save(FLOW_IMG_PATH, quality=95)
    print("Saved flow diagram:", FLOW_IMG_PATH)


def build_pdf():
    generate_wiring_diagram()
    generate_flow_diagram()

    styles = getSampleStyleSheet()
    GREEN_DARK = colors.HexColor("#173F35")
    LIME_BG = colors.HexColor("#EEF6E6")
    BORDER_GREEN = colors.HexColor("#2D6B5D")
    WARN_BG = colors.HexColor("#FFF4D6")
    WARN_BORDER = colors.HexColor("#D9A441")
    LIGHT_GREY = colors.HexColor("#F4F5F0")
    TEXT_DARK = colors.HexColor("#1F2937")

    styles.add(ParagraphStyle(name="TitleMain", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=GREEN_DARK, spaceAfter=3))
    styles.add(ParagraphStyle(name="SubTitleMain", fontName="Helvetica", fontSize=9.5, leading=13, textColor=colors.HexColor("#4B5563"), spaceAfter=8))
    styles.add(ParagraphStyle(name="H2Sec", fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=GREEN_DARK, spaceBefore=6, spaceAfter=4))
    styles.add(ParagraphStyle(name="BodyTxt", fontName="Helvetica", fontSize=8.8, leading=12, textColor=TEXT_DARK, spaceAfter=3))
    styles.add(ParagraphStyle(name="TblHdr", fontName="Helvetica-Bold", fontSize=8.0, textColor=colors.white))
    styles.add(ParagraphStyle(name="TblCell", fontName="Helvetica", fontSize=7.6, leading=10, textColor=TEXT_DARK))
    styles.add(ParagraphStyle(name="CaptionTxt", fontName="Helvetica-Oblique", fontSize=7.8, textColor=colors.HexColor("#6B7280"), alignment=1))

    def styled_table(rows, widths):
        hdr = [Paragraph(h, styles["TblHdr"]) for h in rows[0]]
        body = [[Paragraph(str(c), styles["TblCell"]) for c in r] for r in rows[1:]]
        t = Table([hdr] + body, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), GREEN_DARK),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        return t

    def callout_box(title, lines, bg=LIME_BG, border=BORDER_GREEN):
        content = [Paragraph(f"<b>{title}</b>", styles["BodyTxt"])] + [Paragraph(l, styles["BodyTxt"]) for l in lines]
        t = Table([[content]], colWidths=[17.5 * cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("BOX", (0, 0), (-1, -1), 1.0, border),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return t

    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=1.7 * cm,
        rightMargin=1.7 * cm,
        topMargin=1.4 * cm,
        bottomMargin=1.4 * cm,
        title="AgriPulse Hardware Wiring & System Flow Guide",
    )

    story = []

    # ---------------- PAGE 1: COMPONENTS & VISUAL KIT ----------------
    story.append(Paragraph("AgriPulse — Hardware Kit, Wiring Blueprint & AI Data Flow", styles["TitleMain"]))
    story.append(Paragraph(
        "Complete Engineering Reference for Hardware Assembly, ML Pump Prognostics, and CV Crop Inspection (v3.0)",
        styles["SubTitleMain"],
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=GREEN_DARK, spaceAfter=8))

    story.append(Paragraph("1. Visual Hardware Component Kit (All 13 Physical Modules)", styles["H2Sec"]))
    if KIT_IMG_PATH.exists():
        story.append(RLImage(str(KIT_IMG_PATH), width=16.2 * cm, height=8.8 * cm))
        story.append(Paragraph("Figure 1: Complete AgriPulse Benchtop Kit (Power, Controller, Pump Sensors, and Field Sensors).", styles["CaptionTxt"]))
        story.append(Spacer(1, 3))

    story.append(Paragraph("2. Final Approved Bill of Materials (Pump Bench + Agricultural Field Kit)", styles["H2Sec"]))
    bom_rows = [
        ["Component", "Track / Subsystem", "Role & Key Specification", "Target Signal"],
        ["ESP32 DevKit V1 (30-Pin)", "Core Edge Gateway", "Dual-Core Wi-Fi MCU aggregating 1Hz telemetry to cloud", "All Sensors -> Cloud"],
        ["S-60-12 (12V 5A) + LM2596", "Power Distribution", "12V powers pump; LM2596 steps down to clean 5.0V rail", "Power Supply"],
        ["ADS1115 (16-Bit I2C ADC)", "Precision Analog Hub", "Reads ACS712, Soil, and Rain over I2C (0x48) — zero Wi-Fi conflict", "A0, A1, A2"],
        ["2x ADXL345 Accelerometer", "ML Pump Maintenance", "Vibration #1 Motor Bearing (0x53), #2 Coupling (0x1D)", "sensor_00, sensor_13"],
        ["ACS712 (20A) Current", "ML Pump Maintenance", "Measures 12V DC pump motor current draw in series (via A0)", "sensor_05"],
        ["DS18B20 Waterproof Probe", "ML Pump Maintenance", "Motor housing temp (1-Wire GPIO 4 + 4.7k pull-up)", "sensor_40"],
        ["YF-S201B Flow + AD20P Pump", "ML + CV Correlator", "Water loop delivery rate (GPIO 34 via 10k:10k divider)", "sensor_28"],
        ["Capacitive Soil Sensor v1.2", "CV + Agro Correlation", "Anti-corrosion soil moisture probe (via ADS1115 A1)", "soil_moisture_pct"],
        ["DHT22 Temp & Humidity", "CV + Agro Correlation", "Ambient air temp & humidity for fungal/drought context (GPIO 32)", "air_temp, air_humid"],
        ["Raindrop Module (Optional)", "CV + Agro Correlation", "Detects surface rain drops to prevent false pump-fault alerts (A2)", "is_raining"],
        ["Mobile / Laptop Camera", "Computer Vision (0 EGP)", "Live leaf photo capture directly in browser (FieldVisionPage)", "RGB Leaf Image"],
    ]
    story.append(styled_table(bom_rows, [4.2 * cm, 3.3 * cm, 6.9 * cm, 3.1 * cm]))
    story.append(PageBreak())

    # ---------------- PAGE 2: WIRING SCHEMATIC & PINOUT TABLE ----------------
    story.append(Paragraph("3. Complete Pin-to-Pin Hardware Wiring Diagram", styles["H2Sec"]))
    story.append(RLImage(str(WIRING_IMG_PATH), width=17.5 * cm, height=11.5 * cm))
    story.append(Paragraph("Figure 2: Exact ESP32 30-Pin & ADS1115 Wiring Diagram (includes 4.7k Pull-Up & 10k:10k Protection Divider).", styles["CaptionTxt"]))
    story.append(Spacer(1, 6))

    wiring_rows = [
        ["Module / Sensor", "VCC Pin", "GND Pin", "Signal / Data Connection", "Critical Hardware Rule"],
        ["LM2596 Buck Converter", "IN+ <- 12V+", "IN- / OUT- <- GND", "OUT+ -> ESP32 VIN, ACS712, YF-S201", "Calibrate OUT+ = 5.0V BEFORE plugging ESP32"],
        ["AD20P 12V Water Pump", "Red <- ACS712 IP-", "Black <- 12V GND", "12V+ -> ACS712 IP+ -> IP- -> Pump+", "Never power pump directly from ESP32 pins"],
        ["ADS1115 (I2C 0x48)", "VDD <- 3.3V", "GND & ADDR <- GND", "SDA -> GPIO 21 | SCL -> GPIO 22", "Connect ADDR to GND so address = 0x48"],
        ["ADXL345 #1 (Motor DE)", "VCC <- 3.3V", "GND & SDO <- GND", "SDA -> GPIO 21 | SCL -> GPIO 22", "SDO -> GND sets address 0x53 (sensor_00)"],
        ["ADXL345 #2 (Coupling)", "VCC <- 3.3V", "GND <- GND", "SDA -> GPIO 21 | SCL -> GPIO 22", "SDO -> 3.3V sets address 0x1D (sensor_13)"],
        ["ACS712 20A Current", "VCC <- 5.0V", "GND <- GND", "OUT -> ADS1115 Channel A0", "Wire pump in positive direction (OUT ~2.5-2.8V)"],
        ["DS18B20 Temp Probe", "Red <- 3.3V", "Black <- GND", "Yellow DATA -> ESP32 GPIO 4", "MANDATORY 4.7k resistor: GPIO 4 <-> 3.3V"],
        ["YF-S201B Flow Meter", "Red <- 5.0V", "Black <- GND", "Yellow -> 10k+10k Divider -> GPIO 34", "Divider lowers 5V pulse to 2.5V to protect ESP32"],
        ["DHT22 Temp/Humidity", "VCC <- 3.3V", "GND <- GND", "DATA -> ESP32 GPIO 32", "Black PCB module has built-in pull-up resistor"],
        ["Capacitive Soil v1.2", "VCC <- 3.3V", "GND <- GND", "AOUT -> ADS1115 Channel A1", "Avoids ESP32 ADC2 conflict while Wi-Fi is active"],
        ["Raindrop Module", "VCC <- 3.3V", "GND <- GND", "AO -> ADS1115 Channel A2", "Optional; useful for wet-weather demo test"],
    ]
    story.append(styled_table(wiring_rows, [3.4 * cm, 2.3 * cm, 2.6 * cm, 4.4 * cm, 4.8 * cm]))
    story.append(PageBreak())

    # ---------------- PAGE 3: SYSTEM FLOW & AI INPUTS SPLIT ----------------
    story.append(Paragraph("4. End-to-End System Flow & AI Model Architecture Split", styles["H2Sec"]))
    story.append(RLImage(str(FLOW_IMG_PATH), width=17.5 * cm, height=9.2 * cm))
    story.append(Paragraph("Figure 3: Complete Flow separating Pump ML Predictive Maintenance from Field Computer Vision.", styles["CaptionTxt"]))
    story.append(Spacer(1, 8))

    ai_split_rows = [
        ["AI Track", "Input Signals / Sensors", "Model & Endpoint", "Output & Role in System"],
        [
            "Track A: Machine Learning\n(Pump Health & Faults)",
            "sensor_00 (ADXL345 #1)\nsensor_13 (ADXL345 #2)\nsensor_05 (ACS712 via A0)\nsensor_40 (DS18B20)\nsensor_28 (YF-S201B Flow)",
            "ExtraTreesClassifier + Z-Score\nLive on Railway: POST /predict\n+ Llama-3.3 RAG (/ai/chat)",
            "Predicts early pump faults (Health %, Risk Score), isolates broken part (bearing vs coupling vs blockage), generates LOTO Work Orders.",
        ],
        [
            "Track B: Computer Vision\n(Crop Stress vs Pests)",
            "1. Leaf Photo (Mobile Camera)\n2. Soil Moisture (ADS1115 A1)\n3. Air Temp/Humid (DHT22)\n4. Rain State (ADS1115 A2)\n5. Pump Flow (sensor_28)",
            "YOLOv8 Leaf Disease Detector\n+ Agro-Hydraulic Correlator\nEndpoint: POST /api/v1/crop-scan",
            "Detects leaf diseases/wilting + cross-checks sensors to distinguish Pump Water Shortage from Fungal/Worm Pests or Natural Rain.",
        ],
    ]
    story.append(styled_table(ai_split_rows, [3.5 * cm, 4.4 * cm, 4.4 * cm, 5.2 * cm]))
    story.append(Spacer(1, 8))

    story.append(callout_box(
        "CV Root-Cause Decision Matrix (For the Computer Vision Developer):",
        [
            "1. <b>Healthy Leaf</b> -> Status: Nominal Crop Canopy.",
            "2. <b>Wilting / Dry Stress + Low Soil Moisture + Low Pump Flow (sensor_28) + No Rain</b> -> Diagnosis: <b>Irrigation Failure Caused by Pump Fault!</b> (Triggers immediate link to Pump Maintenance).",
            "3. <b>Spots / Blight / Holes + Normal/Wet Soil + High Air Humidity (DHT22 > 75%) + Normal Pump Flow</b> -> Diagnosis: <b>Independent Pest / Fungal / Worm Infection</b> (Pump is healthy; recommend pesticide/treatment).",
            "4. <b>High Soil Moisture + Raindrop Active</b> -> Diagnosis: <b>Natural Rain Saturation</b> (Recommend pausing irrigation pump to prevent root rot).",
        ],
        bg=LIME_BG,
        border=BORDER_GREEN,
    ))
    story.append(Spacer(1, 8))

    story.append(callout_box(
        "Pre-Power-On Bench Safety Checklist (Read Before Applying 220V!):",
        [
            "1. Adjust <b>LM2596</b> trimmer screw with multimeter until <b>OUT+ reads exactly 5.0V</b> BEFORE connecting ESP32 VIN.",
            "2. Verify <b>10k:10k voltage divider</b> on YF-S201B yellow wire so GPIO 34 never receives > 3.3V.",
            "3. Verify <b>4.7k pull-up resistor</b> is fitted between DS18B20 DATA (GPIO 4) and 3.3V.",
            "4. Run an <b>I2C Scanner sketch</b> on ESP32 first to confirm 3 addresses appear: <b>0x48 (ADS1115), 0x53 (ADXL #1), 0x1D (ADXL #2)</b>.",
        ],
        bg=WARN_BG,
        border=WARN_BORDER,
    ))

    doc.build(story)
    print(f"SUCCESS: Generated {OUT_PDF}")


if __name__ == "__main__":
    build_pdf()
