#ifndef SMARTDOG_SERVO_H
#define SMARTDOG_SERVO_H

void Servo_Init(void);
void Servo_SetAngle1(float angle); // 左前脚 PA10
void Servo_SetAngle2(float angle); // 右前脚 PA8
void Servo_SetAngle3(float angle); // 左后脚 PA11
void Servo_SetAngle4(float angle); // 右后脚 PA9
void Servo_SetAngle5(float angle); // 尾巴 PA15

#endif
