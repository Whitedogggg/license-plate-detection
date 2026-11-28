/*
 * Arduino nhận tốc độ từ STM32 (USART3) và biển số từ laptop (USB), hiển thị lên LCD 16x2
 *
 * Dựa trên sketch_nov27c.ino (repo leduycuong12345/LiDAR-TFmini-Plus, nhánh main 27/11/2026),
 * thêm phần nhận biển số xe vi phạm từ app biển số trên laptop (python app.py --serial COMx).
 *
 * Giao thức:
 *   STM32 -> Arduino (SoftwareSerial D10, 115200): mỗi gói 1 dòng kết thúc bằng '\n'
 *     - "-650 cm/s\n"            -> hiển thị ở dòng 1
 *     - "T=25.3C|H=60%\n"         -> phần trước '|' ở dòng 1, phần sau ở dòng 2
 *   Arduino -> laptop (USB, 9600): "RX: <gói vừa hiện>"  (app đọc tốc độ từ dòng này)
 *   laptop -> Arduino (USB, 9600): "PLATE:51A-123.45\n"   -> biển số ở dòng 2, giữ PLATE_HOLD_MS
 *
 * Nối dây (Arduino Uno/Nano):
 *   STM32 PB10 (USART3_TX)  -> Arduino D10 (RX của SoftwareSerial)
 *   STM32 PB11 (USART3_RX)  -> Arduino D11 (chỉ cần nếu Arduino gửi ngược lại)
 *   STM32 GND               -> Arduino GND   (BẮT BUỘC chung GND)
 *   Arduino USB             -> laptop        (app biển số đọc/ghi cổng COM này)
 *
 * LCD:
 *   - Mặc định dùng module I2C (PCF8574): SDA -> A4, SCL -> A5
 *   - Nếu dùng LCD song song 4-bit: bỏ comment #define LCD_PARALLEL
 *
 * Lưu ý: đóng Serial Monitor của Arduino IDE trước khi chạy app, vì một cổng COM chỉ một chương trình mở được.
 */

// #define LCD_PARALLEL      // bỏ comment nếu dùng LCD không có module I2C
// #define USE_MEGA          // bỏ comment nếu dùng Arduino Mega (dùng Serial1, chân 19 = RX1)

#define UART_BAUD  115200     // phải TRÙNG với baud của USART3 bên STM32
#define USB_BAUD   9600       // phải TRÙNG với --baud của app biển số (mặc định 9600)
#define LCD_COLS   16
#define LCD_ROWS   2
#define BUF_SIZE   33       // đủ cho 2 dòng x 16 ký tự + '\0'
#define PLATE_HOLD_MS 5000UL  // giữ biển số trên dòng 2 bao lâu

// ---------- LCD ----------
#ifdef LCD_PARALLEL
  #include <LiquidCrystal.h>
  // RS, E, D4, D5, D6, D7
  LiquidCrystal lcd(7, 6, 5, 4, 3, 2);
#else
  #include <Wire.h>
  #include <LiquidCrystal_I2C.h>   // thư viện "LiquidCrystal I2C" (Frank de Brabander)
  LiquidCrystal_I2C lcd(0x27, LCD_COLS, LCD_ROWS);  // nếu không hiện, thử 0x3F
#endif

// ---------- UART ----------
#ifdef USE_MEGA
  #define stmSerial Serial1
#else
  #include <SoftwareSerial.h>
  SoftwareSerial stmSerial(10, 11);  // RX, TX
#endif

char rxBuf[BUF_SIZE];
char lastShown[BUF_SIZE] = "";
uint8_t rxIdx = 0;
bool rxError = false;
unsigned long lastRxTime = 0;

// Biển số từ laptop
char usbBuf[BUF_SIZE];
uint8_t usbIdx = 0;
char plateText[LCD_COLS + 1] = "";
bool plateOn = false;
unsigned long plateSince = 0;

// In 1 dòng lên LCD, tự đệm khoảng trắng để xóa ký tự cũ
void printLine(uint8_t row, const char *text) {
  lcd.setCursor(0, row);
  uint8_t i = 0;
  for (; i < LCD_COLS && text[i] != '\0'; i++) {
    lcd.print(text[i]);
  }
  for (; i < LCD_COLS; i++) {
    lcd.print(' ');
  }
}

// Vẽ 1 gói hoàn chỉnh từ STM32 lên LCD
void handlePacket(char *data) {
  char *sep = strchr(data, '|');
  if (sep != NULL) {
    *sep = '\0';                     // tách thành 2 chuỗi
    printLine(0, data);
    printLine(1, sep + 1);
  } else if (strlen(data) > LCD_COLS) {
    printLine(0, data);              // chuỗi dài: tràn xuống dòng 2
    printLine(1, data + LCD_COLS);
  } else {
    printLine(0, data);
    printLine(1, "");
  }
  if (plateOn) printLine(1, plateText);  // đang giữ biển số: tốc độ mới chỉ đổi dòng 1
}

// Xử lý 1 dòng từ laptop
void handleUsbLine(const char *line) {
  if (strncmp(line, "PLATE:", 6) != 0) return;
  strncpy(plateText, line + 6, LCD_COLS);
  plateText[LCD_COLS] = '\0';
  plateOn = true;
  plateSince = millis();
  printLine(1, plateText);
}

void setup() {
  Serial.begin(USB_BAUD);            // nối app biển số qua USB
  stmSerial.begin(UART_BAUD);

#ifdef LCD_PARALLEL
  lcd.begin(LCD_COLS, LCD_ROWS);
#else
  lcd.init();
  lcd.backlight();
#endif

  printLine(0, "Cho du lieu...");
  printLine(1, "UART3 STM32");
  Serial.println(F("Arduino san sang nhan du lieu tu STM32"));
}

void loop() {
  while (stmSerial.available()) {
    char c = stmSerial.read();
    lastRxTime = millis();

    if (c == '\r') continue;         // bỏ qua CR (nếu STM32 gửi "\r\n")

    if (c == '\n') {
      rxBuf[rxIdx] = '\0';
      if (rxIdx > 0 && !rxError) {
        // Gửi MỌI gói hợp lệ lên laptop (kể cả trùng): hai xe liên tiếp cùng tốc độ vẫn là hai lần vi phạm
        Serial.print(F("RX: "));
        Serial.println(rxBuf);
        // Chỉ vẽ lại LCD khi có thay đổi so với lần trước
        if (strcmp(rxBuf, lastShown) != 0) {
          strcpy(lastShown, rxBuf);
          handlePacket(rxBuf);
        }
      }
      rxIdx = 0;
      rxError = false;
    } else if (c < 0x20 || c > 0x7E) {
      rxError = true;                // byte lạ (nhiễu) -> bỏ cả gói này
    } else if (rxIdx < BUF_SIZE - 1) {
      rxBuf[rxIdx++] = c;
    } else {
      rxError = true;                // quá dài (mất '\n', 2 gói dính nhau) -> bỏ gói
    }
  }

  while (Serial.available()) {       // biển số từ laptop
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      usbBuf[usbIdx] = '\0';
      handleUsbLine(usbBuf);
      usbIdx = 0;
    } else if (usbIdx < BUF_SIZE - 1) {
      usbBuf[usbIdx++] = c;
    }
  }

  if (plateOn && millis() - plateSince >= PLATE_HOLD_MS) {  // hết giờ giữ biển số
    plateOn = false;
    printLine(1, "");
  }

  // Báo mất kết nối nếu 5 giây không nhận được gì
  if (lastRxTime != 0 && millis() - lastRxTime > 5000) {
    printLine(0, "Mat ket noi");
    printLine(1, "STM32...");
    lastShown[0] = '\0';             // để lần nhận lại sau đó vẫn hiển thị
    lastRxTime = 0;
  }
}
