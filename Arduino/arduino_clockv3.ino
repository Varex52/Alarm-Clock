#include <Adafruit_I2CDevice.h>
#include "RTClib.h"
#include <Wire.h>
#include "rgb_lcd.h"

// Constants
#define STATE_MAIN_SELECT 0
#define STATE_SET_TIME 1
#define STATE_SET_DATE 2
#define CLOCK 3

// Cursor positions
#define POS_TIME 0
#define POS_DATE 1
#define POS_DONE 2

// Pin definitions
const int joyStickXPin = A0;
const int joyStickYPin = A1;
const int buzzerPin = 8;
const int buttonPin = 3;

// Display object
rgb_lcd lcd;
RTC_DS1307 rtc;

// Time variables
int hours = 0;
int minutes = 0;
int seconds = 0;
int day = 1;
int month = 1;
int year = 2000;
String timeString = "";
String dateString = "";

// Alarm variables
String alarmString = "----";
int alarmHours = 12;
int alarmMinutes = 0;
int alarmDay = 1;
int alarmMonth = 1;
int alarmYear = 2023;
boolean alarmCreated = false;
boolean alarmOn = false;
boolean alarmTriggered = false;

// State variables
int settingMode = 0; // 0=normal, 1=set hours, 2=set minutes
boolean isSettingAlarm = false;
int uiState = CLOCK;
int cursorPos = POS_TIME;
int editField = 0; // 0=hours,1=minutes in time mode; 0=day,1=month,2=year in date mode
boolean sleepModeActive = false;

// Timing variables
unsigned long lastUpdate = 0;
unsigned long lastSecond = 0;
unsigned long lastPiSync = 0;
unsigned long timeInSettingMode = 0;
unsigned long settingModeStartTime = 0;

// Button state
int lastButtonState = LOW;

// SETUP AND MAIN LOOP

void setup() {
  Serial.begin(9600);

  pinMode(buzzerPin, OUTPUT);
  digitalWrite(buzzerPin, LOW);
  pinMode(buttonPin, INPUT);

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
  alarmCreated = false;
}

void loop() {
  unsigned long currentMillis = millis();
  readButton();

  // Always check for serial data
  if (Serial.available()) {
    String oldTimeString = timeString;
    String oldDateString = dateString;

    readData();

    // Only update RTC if we're not in setting mode
    if (!isSettingAlarm) {
      lastPiSync = currentMillis;
      rtc.adjust(DateTime(year, month, day, hours, minutes, seconds));
    }
  }

  // Regular time update (once per second)
  if (currentMillis - lastSecond >= 1000) {
    lastSecond = currentMillis;

    if (!isSettingAlarm) {
      updateTime();
      displayTopRow();
      displayBottomRow();
    }
  }

  // Joystick handling
  if (isSettingAlarm) {
    readJoystick();
  } else if (analogRead(joyStickXPin) >= 1000) {
    settingModeStartTime = millis();
    enterAlarmSetting();
    delay(500); // Debounce
  }
}

// TIME MANAGEMENT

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
  if (alarmCreated && alarmOn && hours == alarmHours && minutes == alarmMinutes && seconds == 0 && !alarmTriggered) {
    triggerAlarm();
  }
}

void updateTimeAfterSetting() {
  // Add the seconds we were in setting mode
  seconds += (timeInSettingMode % 60);
  minutes += (timeInSettingMode / 60);

  // Normalize time
  if (seconds >= 60) {
    seconds %= 60;
    minutes++;
  }
  if (minutes >= 60) {
    minutes %= 60;
    hours++;
  }
  if (hours >= 24) {
    hours %= 24;
    incrementDate();
  }

  // Update RTC with corrected time
  rtc.adjust(DateTime(year, month, day, hours, minutes, seconds));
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
    return (y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)) ? 29 : 28;
  } else if (m == 4 || m == 6 || m == 9 || m == 11) {
    return 30;
  } else {
    return 31;
  }
}

void getRTCTime() {
  DateTime now = rtc.now();
  hours = now.hour();
  minutes = now.minute();
  seconds = now.second();
  day = now.day();
  month = now.month();
  year = now.year();
}

// SERIAL COMMUNICATION

void readData() {
  // Reset strings before reading
  timeString = "";
  dateString = "";
  dateRead = false;

  // Keep reading until we run out of data or reach a timeout
  unsigned long startTime = millis();
  while (Serial.available() && (millis() - startTime < 500)) {
    char c = Serial.read();

    // Handle alarm commands(format:A:HH:MM/DD:MM:YYYY\n)
    if (c == 'A') {
      String alarmCmd = Serial.readStringUntil('\n');
      parseAlarmCommand(alarmCmd);
    }

    // Handle sleep mode activated
    if (c == 'S') {
      sleepModeActive = !sleepModeActive;
      if (sleepModeActive) {
        lcd.setRGB(30, 30, 30);
      } else {
        lcd.setRGB(0, 128, 255);
      }
      String clearString = Serial.readStringUntil('\n');
    }

    // Handle time data
    if (!dateRead && c != 'D' && c != '\n') {
      timeString += c;
    }
    // End of time data
    else if (!dateRead && c == '\n' && timeString.length() > 0) {
      if (timeString.length() == 8) {
        hours = timeString.substring(0, 2).toInt();
        minutes = timeString.substring(3, 5).toInt();
        seconds = timeString.substring(6, 8).toInt();
      }
    }
    // Start of date data
    else if (c == 'D') {
      dateRead = true;
    }
    // Process date data
    else if (dateRead && c != '\n') {
      dateString += c;
    }
    // End of date data
    else if (dateRead && c == '\n') {
      if (dateString.length() == 10) {
        day = dateString.substring(0, 2).toInt();
        month = dateString.substring(3, 5).toInt();
        year = dateString.substring(6, 10).toInt();
      }
      break;
    }
  }

  // Clear any remaining data in the buffer
  while (Serial.available()) {
    Serial.read();
  }
}

void parseAlarmCommand(String input) {
  if (input.startsWith(":")) {
    int timeDivider = input.indexOf('/');
    if (timeDivider != -1) {
      String timePart = input.substring(1, timeDivider);

      alarmHours = timePart.substring(0, 2).toInt();
      alarmMinutes = timePart.substring(3, 5).toInt();

      String datePart = input.substring(timeDivider + 1);
      alarmDay = datePart.substring(0, 2).toInt();
      alarmMonth = datePart.substring(3, 5).toInt();
      alarmYear = datePart.substring(6, 10).toInt();

      Serial.println(datePart);

      alarmCreated = true;
      alarmOn = true;
      updateAlarmString();
    }
  }
}

// ALARM FUNCTIONS

void triggerAlarm() {
  alarmTriggered = true;
  lcd.setRGB(255, 0, 0);

  // Beep pattern
  for (int i = 0; i < 3; i++) {
    tone(buzzerPin, 1000, 200);
    delay(200);
    noTone(buzzerPin);
    delay(100);
  }

  // Wait for joystick press to dismiss
  while (analogRead(joyStickXPin) < 1000) {
    if ((millis() / 500) % 2 == 0) {
      lcd.setRGB(255, 0, 0);
    } else {
      lcd.setRGB(0, 0, 255);
    }
    delay(100);
  }

  // Turn off alarm
  alarmTriggered = false;
  lcd.setRGB(0, 128, 255);
  resetState();
  delay(500);
}

void updateAlarmString() {
  alarmString = "";
  if (alarmHours < 10) alarmString += '0';
  alarmString += String(alarmHours);
  alarmString += ':';
  if (alarmMinutes < 10) alarmString += '0';
  alarmString += String(alarmMinutes);
}

// INPUT HANDLING

void readButton() {
  int buttonState = digitalRead(buttonPin);
  if (buttonState == LOW) {
    if (alarmCreated) {
      alarmOn = !alarmOn;
    }
  }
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

void handleMainScreenInput(int X, int Y) {
  // Click - select
  if (X >= 1000) {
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
    return;
  }
  // Up/Down - change value
  if (Y >= 700) {
    if (editField == 0) alarmDay = (alarmDay % daysInMonth(alarmMonth, alarmYear)) + 1;
    else if (editField == 1) alarmMonth = (alarmMonth % 12) + 1;
    else alarmYear = constrain(alarmYear + 1, 2023, 2099);
    drawDateScreen();
    return;
  }
  if (Y <= 300) {
    if (editField == 0) alarmDay = (alarmDay - 2 + daysInMonth(alarmMonth, alarmYear)) % daysInMonth(alarmMonth, alarmYear) + 1;
    else if (editField == 1) alarmMonth = (alarmMonth - 2 + 12) % 12 + 1;
    else alarmYear = constrain(alarmYear - 1, 2023, 2099);
    drawDateScreen();
    return;
  }
  // Left/Right - switch field
  if (X <= 300 && editField > 0) {
    editField--;
    drawDateScreen();
    return;
  }
  if (X >= 700 && editField < 2) {
    editField++;
    drawDateScreen();
    return;
  }
}

// ALARM SETTING INTERFACE

void enterAlarmSetting() {
  isSettingAlarm = true;
  uiState = STATE_MAIN_SELECT;
  cursorPos = POS_TIME;
  lcd.setRGB(0, 255, 128);

  if (!alarmCreated) {
    alarmMinutes = minutes;
    alarmHours = hours;
    alarmDay = day;
    alarmMonth = month;
    alarmYear = year;
  }
  setAlarmState();
  drawMainScreen();
}

void exitAlarmSetting() {
  // Calculate elapsed time in setting mode
  timeInSettingMode = (millis() - settingModeStartTime) / 1000;

  // Update time to account for the setting mode delay
  updateTimeAfterSetting();

  isSettingAlarm = false;

  // Format alarm time for display
  if (alarmHours < 10) {
    alarmString = "0" + String(alarmHours);
  } else {
    alarmString = String(alarmHours);
  }
  alarmString += ":";
  if (alarmMinutes < 10) {
    alarmString += "0" + String(alarmMinutes);
  } else {
    alarmString += String(alarmMinutes);
  }

  alarmCreated = true;
  alarmOn = true;

  // Tell Pi about the alarm
  Serial.print("A:");
  Serial.print(alarmHours < 10 ? "0" : "");
  Serial.print(alarmHours);
  Serial.print(":");
  Serial.print(alarmMinutes < 10 ? "0" : "");
  Serial.println(alarmMinutes);

  resetState();
  delay(500); // Debounce
}

void setAlarmState() {
  lcd.clear();
  lcd.setRGB(0, 255, 128);
  lcd.setCursor(0, 0);
  lcd.print("------SET-------");
  lcd.setCursor(0, 1);
  lcd.print("-TIME and DATE-");
  delay(1000);
}

// DISPLAY FUNCTIONS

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
  lcd.setCursor(12, 0);
  lcd.print("Save");

  // Draw cursor
  if (cursorPos == POS_TIME) {
    lcd.setCursor(5, 0);
    lcd.print(">");
  } else if (cursorPos == POS_DATE) {
    lcd.setCursor(5, 1);
    lcd.print(">");
  } else { // POS_DONE
    lcd.setCursor(11, 0);
    lcd.print(">");
  }
}

void drawTimeScreen() {
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Set Time:");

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

void displayTopRow() {
  char timeStr[9];
  String topStr;

  sprintf(timeStr, "%02d:%02d:%02d", hours, minutes, seconds);
  topStr = String(timeStr);

  if (alarmCreated) {
    topStr += " | " + alarmString;
  }

  lcd.setCursor(0, 0);
  lcd.print("                ");
  lcd.setCursor(0, 0);
  lcd.print(topStr);
}

void displayBottomRow() {
  char dateStr[11];
  sprintf(dateStr, "%02d-%02d-%04d", day, month, year);
  lcd.setCursor(0, 1);
  lcd.print("                ");
  lcd.setCursor(0, 1);
  lcd.print(dateStr);

  if (alarmCreated) {
    if (alarmOn) {
      lcd.setCursor(14, 1);
      lcd.print("On");
    }
    else {
      lcd.setCursor(13, 1);
      lcd.print("Off");
    }
  }
}

void resetState() {
  lcd.setRGB(0, 128, 255);
  displayTopRow();
  displayBottomRow();
  uiState = CLOCK;
}