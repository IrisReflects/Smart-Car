#include "usart.h"

UART_HandleTypeDef huart1;
UART_HandleTypeDef huart2;
UART_HandleTypeDef huart3;

static void UART_Init(UART_HandleTypeDef *uart, USART_TypeDef *instance, uint32_t baud)
{
    uart->Instance = instance;
    uart->Init.BaudRate = baud;
    uart->Init.WordLength = UART_WORDLENGTH_8B;
    uart->Init.StopBits = UART_STOPBITS_1;
    uart->Init.Parity = UART_PARITY_NONE;
    uart->Init.Mode = UART_MODE_TX_RX;
    uart->Init.HwFlowCtl = UART_HWCONTROL_NONE;
    uart->Init.OverSampling = UART_OVERSAMPLING_16;
    if (HAL_UART_Init(uart) != HAL_OK) {
        Error_Handler();
    }
}

void MX_USART1_UART_Init(void)
{
    UART_Init(&huart1, USART1, 115200); // H1，USB 转 TTL
}

void MX_USART2_UART_Init(void)
{
    UART_Init(&huart2, USART2, 9600); // H2，蓝牙透传
}

void MX_USART3_UART_Init(void)
{
    UART_Init(&huart3, USART3, 115200); // ASRPRO
}

void HAL_UART_MspInit(UART_HandleTypeDef *uart)
{
    GPIO_InitTypeDef pin = {0};
    GPIO_TypeDef *port;
    uint16_t tx, rx;
    IRQn_Type irq;

    if (uart->Instance == USART1) {
        __HAL_RCC_USART1_CLK_ENABLE();
        __HAL_RCC_GPIOB_CLK_ENABLE();
        __HAL_AFIO_REMAP_USART1_ENABLE();
        __HAL_AFIO_REMAP_SWJ_NOJTAG(); // 释放 PA15 给尾巴，保留 SWD
        port = GPIOB;
        tx = GPIO_PIN_6;
        rx = GPIO_PIN_7;
        irq = USART1_IRQn;
    } else if (uart->Instance == USART2) {
        __HAL_RCC_USART2_CLK_ENABLE();
        __HAL_RCC_GPIOA_CLK_ENABLE();
        port = GPIOA;
        tx = GPIO_PIN_2;
        rx = GPIO_PIN_3;
        irq = USART2_IRQn;
    } else {
        __HAL_RCC_USART3_CLK_ENABLE();
        __HAL_RCC_GPIOB_CLK_ENABLE();
        port = GPIOB;
        tx = GPIO_PIN_10;
        rx = GPIO_PIN_11;
        irq = USART3_IRQn;
    }

    pin.Pin = tx;
    pin.Mode = GPIO_MODE_AF_PP;
    pin.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(port, &pin);
    pin.Pin = rx;
    pin.Mode = GPIO_MODE_INPUT;
    pin.Pull = GPIO_PULLUP; // 排针空置时保持串口空闲电平
    HAL_GPIO_Init(port, &pin);
    HAL_NVIC_SetPriority(irq, 5, 0);
    HAL_NVIC_EnableIRQ(irq);
}
