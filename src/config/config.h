#ifndef CONFIG_H
#define CONFIG_H

// Настройки Wi-Fi
#define AP_SSID "ESP32_AP"      // Имя точки доступа
#define AP_PASSWORD "password"  // Пароль для точки доступа
#define NUM_STRIPS 6
const int numLEDsPerStrip[NUM_STRIPS] = {288, 288, 288, 288, 288, 288};

// Telegram bot settings
#define BOT_TOKEN "REDACTED"  // Replace with your Telegram bot token


#endif
