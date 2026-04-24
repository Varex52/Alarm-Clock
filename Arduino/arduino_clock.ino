#include <Adafruit_I2CDevice.h>
#include "RTClib.h"
#include <Wire.h>
#include "rgb_lcd.h"


rgb_lcd lcd;
RTC_DS1307 rtc;

// Joystick pins
const int joyStickXPin = A0;
const int joyStickYPin = A1;
const int buzzerPin = 8;

String timeString = "";
String dateString = "";
String alarmString = "-----";

unsigned long lastUpdate = 0;
unsigned long lastSecond = 0;
unsigned long lastPiSync = 0;
boolean dateRead = false;

int hours = 0;
int minutes = 0;
int seconds = 0;
int day = 1;
int month = 1;
int year = 2000;

int settingMode = 0; // 0=normal, 1=set hours, 2=set minutes

int alarmHours = 12;
int alarmMinutes = 0;
int alarmDay = 1;
int alarmMonth = 1;
int alarmYear = 2023;
boolean alarmEnabled = false;
boolean alarmTriggered = false;
boolean isSettingAlarm = false;

// UI State Machine
#define STATE_MAIN_SELECT 0
#define STATE_SET_TIME 1
#define STATE_SET_DATE 2
#define CLOCK 3

// Cursor positions
#define POS_TIME 0
#define POS_DATE 1
#define POS_DONE 2

int uiState = CLOCK;
int cursorPos = POS_TIME;
int editField = 0; // 0=hours, 1=minutes in time mode; 0=day, 1=month, 2=year in date mode


void setup() {
  Serial.begin(9600);

  pinMode(buzzerPin, OUTPUT);
  digitalWrite(buzzerPin, LOW);

  
  rtc.begin();
  lcd.begin(16, 2);
  lcd.setRGB(0, 128, 255);
  lcd.setCursor(0, 0);
  lcd.print("Clockwise");
  rtc.adjust(DateTime(1999, 1, 1, 0, 0, 0));
  readData();
  if (year == 2000) {
    getRTCTime();
  }
  rtc.adjust(DateTime(year, month, day, hours, minutes, seconds));

  // Load alarm from EEPROM if needed
  // alarmHours = EEPROM.read(0);
  // alarmMinutes = EEPROM.read(1);
  
}

void loop() {
  unsigned long currentMillis = millis();

  if (Serial.available()) {
    readData();
    lastPiSync = currentMillis;
    rtc.adjust(DateTime(year, month, day, hours, minutes, seconds));
  }

  if (currentMillis - lastSecond >= 1000) {
    lastSecond += 1000;
    updateTime();

    if (!isSettingAlarm) {
      displayTime();
      displayDate();
    }
  }

  if (isSettingAlarm) {
    readJoystick();
  } else if (analogRead(joyStickXPin) >= 1000) {
    enterAlarmSetting();
    delay(500); //bounce
  }
}

void getRTCTime() {
  DateTime now = rtc.now();

  hours = now.hour();
  minutes = now.minute();
  seconds = now.second();
  day = now.day();
  month = now.month();
  year =  now.year();
}

void readData() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      if (timeString.length() == 8) {
        hours = timeString.substring(0, 2).toInt();
        minutes = timeString.substring(3, 5).toInt();
        seconds = timeString.substring(6, 8).toInt();
        timeString = "";
      }
      break;
    }
    else {
      timeString += c;
    }
  }

  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'D') {
      dateRead = true;
    } else if (dateRead) {
      if (c == '\n')  {
        day = dateString.substring(0, 2).toInt();
        month = dateString.substring(3, 5).toInt();
        year = dateString.substring(6, 10).toInt();
        dateRead = false;
        dateString = "";
        break;
      } else {
        dateString += c;
      }
    }
  }
}

// Alarm Setting Interface
void enterAlarmSetting() {
  isSettingAlarm = true;
  uiState = STATE_MAIN_SELECT;
  cursorPos = POS_TIME;
  lcd.setRGB(0, 255, 128);
  setAlarmState();
  drawMainScreen();
}

void exitAlarmSetting() {
  isSettingAlarm = false;
  Serial.print(alarmHours);
  Serial.print(" ");
  Serial.print(alarmMinutes);
  Serial.println("BLAH");
  alarmString = String(alarmHours) + ":" + String(alarmMinutes);
  Serial.println(alarmString);
  // Save to EEPROM if needed
  // EEPROM.write(0, alarmHours);
  // EEPROM.write(1, alarmMinutes);
  resetState();
  delay(800); //bounce
}

void readJoystick() {
  int X = analogRead(joyStickXPin);
  int Y = analogRead(joyStickYPin);

  switch (uiState) {
    case STATE_MAIN_SELECT:
      handleMainScreenInput(X, Y);
      break;
    case STATE_SET_TIME:
      handleTimeScreenInput(X, Y);
      break;
    case STATE_SET_DATE:
      handleDateScreenInput(X, Y);
      break;
  }
  delay(200);
}

void setAlarmState() {
  isSettingAlarm = true;
  lcd.clear();
  lcd.setRGB(0, 255, 128);
  lcd.setCursor(0, 0);
  lcd.print("------SET-------");
  lcd.setCursor(0, 1);
  lcd.print("-TIME and DATE-");
  delay(1000);
}

void drawMainScreen() {
  lcd.clear();

  // Time row
  lcd.setCursor(0, 0);
  lcd.print("Time: ");
  lcd.print(alarmHours < 10 ? "0" : "");
  lcd.print(alarmHours);
  lcd.print(":");
  lcd.print(alarmMinutes < 10 ? "0" : "");
  lcd.print(alarmMinutes);

  // Date row
  lcd.setCursor(0, 1);
  lcd.print("Date: ");
  lcd.print(alarmDay < 10 ? "0" : "");
  lcd.print(alarmDay);
  lcd.print("-");
  lcd.print(alarmMonth < 10 ? "0" : "");
  lcd.print(alarmMonth);
  lcd.print("-");
  lcd.print(alarmYear);

  // Done symbol and cursor
  lcd.setCursor(15, 0);
  lcd.print("O");

  // Draw cursor
  if (cursorPos == POS_TIME) {
    lcd.setCursor(5, 0);
    lcd.print(">");
  } else if (cursorPos == POS_DATE) {
    lcd.setCursor(5, 1);
    lcd.print(">");
  } else { // POS_DONE
    lcd.setCursor(14, 0);
    lcd.print(">");
  }
}

void drawTimeScreen() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Set Time:");

  // Time display with cursor
  lcd.setCursor(0, 1);
  if (editField == 0) lcd.print(">");
  else lcd.print(" ");
  lcd.print(alarmHours < 10 ? "0" : "");
  lcd.print(alarmHours);

  lcd.print(":");

  if (editField == 1) lcd.print(">");
  else lcd.print(" ");
  lcd.print(alarmMinutes < 10 ? "0" : "");
  lcd.print(alarmMinutes);
}

void drawDateScreen() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Set Date:");

  // Date display with cursor
  lcd.setCursor(0, 1);
  if (editField == 0) lcd.print(">");
  else lcd.print(" ");
  lcd.print(alarmDay < 10 ? "0" : "");
  lcd.print(alarmDay);

  lcd.print("-");

  if (editField == 1) lcd.print(">");
  else lcd.print(" ");
  lcd.print(alarmMonth < 10 ? "0" : "");
  lcd.print(alarmMonth);

  lcd.print("-");

  if (editField == 2) lcd.print(">");
  else lcd.print(" ");
  lcd.print(alarmYear);
}

void handleMainScreenInput(int X, int Y) {
    // Click - select
  if (X >= 1000) {
    Serial.println("Clicked");
    if (cursorPos == POS_TIME) {
      uiState = STATE_SET_TIME;
      editField = 0;
      drawTimeScreen();
      return;
    } else if (cursorPos == POS_DATE) {
      uiState = STATE_SET_DATE;
      editField = 0;
      drawDateScreen();
      return;
    } else { // POS_DONE
      Serial.println("clicked: END DETECTED");
      exitAlarmSetting();
      return;
    }
  }
  // Up/Down - switch between time and date
  if (Y >= 700 && cursorPos > POS_TIME) {
    cursorPos--;
    drawMainScreen();
    return;
  } 
  if (Y <= 300 && cursorPos < POS_DONE) {
    cursorPos++;
    drawMainScreen();
    return;
  }
  // Right - move to Done
  if (X >= 700 && cursorPos < POS_DONE) {
    cursorPos = POS_DONE;
    drawMainScreen();
    return;
  }
  // Left - move from Done to time/date
  if (X <= 300 && cursorPos == POS_DONE) {
    cursorPos = POS_TIME;
    drawMainScreen();
    return;
  }
}

void handleTimeScreenInput(int X, int Y) {
  // Click on Done
  if (X >= 1000) {
    uiState = STATE_MAIN_SELECT;
    drawMainScreen();
    return;
  }
  // Up/Down - change value
  if (Y >= 700) {
    if (editField == 0) alarmHours = (alarmHours + 1) % 24;
    else alarmMinutes = (alarmMinutes + 1) % 60;
    drawTimeScreen();
    return;
  } 
  if (Y <= 300) {
    if (editField == 0) alarmHours = (alarmHours + 23) % 24;
    else alarmMinutes = (alarmMinutes + 59) % 60;
    drawTimeScreen();
    return;
  }
  // Left/Right - switch field
  if (X <= 300 && editField > 0) {
    editField--;
    drawTimeScreen();
    return;
  } else if (X >= 700 && editField < 1) {
    editField++;
    drawTimeScreen();
    return;
  }
}

void handleDateScreenInput(int X, int Y) {
  // Click on Done
  if (X >= 1000) {
    uiState = STATE_MAIN_SELECT;
    drawMainScreen();
  }
  // Up/Down - change value
  if (Y >= 700) {
    if (editField == 0) alarmDay = (alarmDay % daysInMonth(alarmMonth, alarmYear)) + 1;
    else if (editField == 1) alarmMonth = (alarmMonth % 12) + 1;
    else alarmYear = constrain(alarmYear + 1, 2023, 2099);
    drawDateScreen();
  } 
  if (Y <= 300) {
    if (editField == 0) alarmDay = (alarmDay - 2 + daysInMonth(alarmMonth, alarmYear)) % daysInMonth(alarmMonth, alarmYear) + 1;
    else if (editField == 1) alarmMonth = (alarmMonth - 2 + 12) % 12 + 1;
    else alarmYear = constrain(alarmYear - 1, 2023, 2099);
    drawDateScreen();
  }
  // Left/Right - switch field
  if (X <= 300 && editField > 0) {
    editField--;
    drawDateScreen();
  } 
  if (X >= 700 && editField < 2) {
    editField++;
    drawDateScreen();
  }
  
}


void resetState() {
    lcd.setRGB(0, 128, 255);
    displayTime();
    displayDate();
    uiState = CLOCK;
}

// Add this function to handle alarm triggering
void triggerAlarm() {
    lcd.setRGB(255, 0, 0); // Red background for alarm
    tone(buzzerPin, 1000, 200); // Beep for 200ms
    delay(200);
    noTone(buzzerPin);
   
    // Alarm will stay active until user presses joystick
    while (analogRead(joyStickXPin) < 1000) {
        // Wait for joystick press
        delay(100);
    }
   
    // Turn off alarm
    lcd.setRGB(0, 128, 255); // Return to normal color
    resetState();
}

void displayTime() {
  char timeStr[9];
  String topStr;
  
  sprintf(timeStr, "%02d:%02d:%02d", hours, minutes, seconds);

  topStr = String(timeStr) + "  |" + alarmString;
  
  
  lcd.setCursor(0, 0);
  
  lcd.print("                ");
  
  lcd.setCursor(0, 0);
  lcd.print(topStr);
}


void displayDate() {
  char dateStr[10];
  sprintf(dateStr, "%02d-%02d-%02d", day, month, year);
  lcd.setCursor(0, 1);
  lcd.print("                ");
  lcd.setCursor(0, 1);
  lcd.print(dateStr);
}


void updateTime() {
  seconds++;

  if (seconds >= 60) {
    seconds = 0;
    minutes++;
    if (minutes >= 60) {
      minutes = 0;
      hours++;
      if (hours >= 24) {
        hours = 0;
        incrementDate();
      }
    }
  }

  // Check alarm
    if (alarmEnabled && hours == alarmHours && minutes == alarmMinutes && seconds == 0) {
        triggerAlarm();
    }

}

void incrementDate() {
  day++;

  if (day > daysInMonth(month, year)) {
    day = 1;
    month++;
    if (month > 12) {
      month = 1;
      year++;
    }
  }
}

int daysInMonth(int m, int y) {
  if (m == 2) {
    return (y % 4 == 0 && (y % 1000 != 0 || y % 400 == 0)) ? 29 : 28;
  } else if (m == 4 | m == 6 || m == 9 || m == 11) {
    return 30;
  } else {
    return 31;
  }
}
