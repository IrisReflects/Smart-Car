#include "Servo.h"
#include "tim.h"

// 每个计数为 1 μs，沿用原版 500～2500 μs 的舵机脉宽。
static uint16_t Pulse(float angle)
{
    return (uint16_t)(500 + angle / 180 * 2000);
}

void Servo_Init(void)
{
    HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_1);
    HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_2);
    HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_3);
    HAL_TIM_PWM_Start(&htim1, TIM_CHANNEL_4);
    HAL_TIM_PWM_Start(&htim2, TIM_CHANNEL_1);
}

// 左侧舵机镜像安装，沿用原版角度方向。
void Servo_SetAngle1(float angle)
{
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_3, Pulse(180 - angle));
}

void Servo_SetAngle2(float angle)
{
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_1, Pulse(angle));
}

void Servo_SetAngle3(float angle)
{
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_4, Pulse(180 - angle));
}

void Servo_SetAngle4(float angle)
{
    __HAL_TIM_SET_COMPARE(&htim1, TIM_CHANNEL_2, Pulse(angle));
}

void Servo_SetAngle5(float angle)
{
    __HAL_TIM_SET_COMPARE(&htim2, TIM_CHANNEL_1, Pulse(angle));
}
