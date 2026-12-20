#include "app_main.h"
#include "Move.h"
#include "OLED.h"
#include "Servo.h"
#include "usart.h"
#include <stdlib.h>
#include <string.h>

#define JOY_TIMEOUT_MS 1500U
#define JOY_DEAD_ZONE 20
#define MAX_ACTION_BATCH 2U

typedef enum {
    NONE = 0,
    // 这五个动作和语音共用原版动作编号。
    SIT = 0x02,
    DOWN = 0x04,
    FORWARD = 0x05,
    BACK = 0x06,
    LEFT = 0x07,
    RIGHT = 0x08,
    TAIL = 0x12,
    STOP = 0x80,
    PING,
    JOY_LEFT,
    JOY_RIGHT,
    JOY_FORWARD,
    JOY_BACK
} Command;

// 实机确认原版两套前后步态在本车上的方向相反。
#define WALK_FORWARD MOVE_BEHIND
#define WALK_BACK MOVE_FORWARD

typedef struct {
    uint8_t byte;
    char line[16];
    uint8_t length;
    volatile uint8_t pong_pending;
} SerialInput;

static SerialInput inputs[2];
static volatile Command pending;
static volatile uint8_t pending_count;
static volatile uint8_t voice_command;
static uint8_t voice_byte;

static MoveState_t joystick_move = MOVE_IDLE;
static uint32_t joystick_time;

static uint8_t IsAction(Command command)
{
    return command > NONE && command < STOP;
}

static Command ReadJoystick(const char *line)
{
    char *separator, *end;
    const char *first = line + 4;
    long x = strtol(first, &separator, 10);
    if (separator == first || *separator != ',') return NONE;
    const char *second = separator + 1;
    long y = strtol(second, &end, 10);
    if (end == second || *end || x < -100 || x > 100 || y < -100 || y > 100) return NONE;

    // 只执行偏移较大的方向，斜推幅度相同时优先前后。
    if (labs(x) <= JOY_DEAD_ZONE && labs(y) <= JOY_DEAD_ZONE) return STOP;
    if (labs(x) > labs(y)) return x < 0 ? JOY_LEFT : JOY_RIGHT;
    return y > 0 ? JOY_FORWARD : JOY_BACK;
}

static Command ReadCommand(SerialInput *input)
{
    if (input->byte != '\r' && input->byte != '\n') {
        if (input->byte == ' ' || input->byte == '\t') {
            return NONE;
        }
        if (input->length < sizeof(input->line) - 1) {
            char byte = (char)input->byte;
            if (byte >= 'a' && byte <= 'z') {
                byte -= 'a' - 'A';
            }
            input->line[input->length++] = byte;
        } else {
            input->length = sizeof(input->line); // 丢弃过长行，等下一个换行
        }
        return NONE;
    }

    uint8_t length = input->length;
    input->length = 0;
    if (!length || length >= sizeof(input->line)) {
        return NONE;
    }

    input->line[length] = '\0';
    if (!strncmp(input->line, "JOY,", 4)) return ReadJoystick(input->line);
    if (!strcmp(input->line, "STOP"))    return STOP;
    if (!strcmp(input->line, "PING"))    return PING;
    if (!strcmp(input->line, "LEFT"))    return LEFT;
    if (!strcmp(input->line, "RIGHT"))   return RIGHT;
    if (!strcmp(input->line, "SIT"))     return SIT;
    if (!strcmp(input->line, "DOWN"))    return DOWN;
    if (!strcmp(input->line, "FWD"))     return FORWARD;
    if (!strcmp(input->line, "BACK"))    return BACK;
    if (!strcmp(input->line, "TAIL"))    return TAIL;
    return NONE;
}

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *uart)
{
    if (uart == &huart3) {
        voice_command = voice_byte;
        HAL_UART_Receive_IT(uart, &voice_byte, 1);
        return;
    }

    SerialInput *input = &inputs[uart == &huart2];
    Command command = ReadCommand(input);
    // 停止命令优先，动作状态统一由主循环修改。
    if (command == PING) {
        input->pong_pending = 1;
    } else if (command == STOP || (command != NONE && pending != STOP)) {
        // 连续收到同一动作时保留第二次，STOP 仍可覆盖它。
        pending_count = IsAction(command) && command == pending ? MAX_ACTION_BATCH : 1;
        pending = command;
    }
    HAL_UART_Receive_IT(uart, &input->byte, 1);
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *uart)
{
    if (uart == &huart3) {
        HAL_UART_Receive_IT(uart, &voice_byte, 1);
        return;
    }

    SerialInput *input = &inputs[uart == &huart2];
    input->length = sizeof(input->line); // 错帧剩余字节不能拼成新命令
    HAL_UART_Receive_IT(uart, &input->byte, 1);
}

static void Stop(void)
{
    joystick_move = MOVE_IDLE;
    Face_Mode = 1;
    Move_Start_Continuous(MOVE_STAND, 1);
    Servo_SetAngle5(90);
}

static const struct {
    uint8_t code;
    uint8_t face;
    uint8_t count;
    MoveState_t move;
} actions[] = {
    {0x01, 0, 1, MOVE_SLEEP},
    {SIT,  1, 1, MOVE_DunXia},
    {0x03, 5, 1, MOVE_STAND},
    {DOWN,    1, 1, MOVE_PaXia},
    {FORWARD, 2, 2, WALK_FORWARD},
    {BACK,    2, 2, WALK_BACK},
    {LEFT,  2, 5, MOVE_LEFT},
    {RIGHT, 2, 5, MOVE_RIGHT},
    {0x09, 2, 1, MOVE_SHAKE_QIANHOU},
    {0x10, 4, 1, MOVE_FAST_SHAKE_QIANHOU},
    {0x11, 4, 1, MOVE_FAST_SHAKE_QIANHOU},
    {TAIL, 2, 1, MOVE_WAG_TAIL}
};

static unsigned FindAction(uint8_t code)
{
    unsigned i = 0;
    while (i < sizeof(actions) / sizeof(actions[0]) && actions[i].code != code) {
        ++i;
    }
    return i;
}

static void RunAction(uint8_t code, uint8_t requests)
{
    unsigned i = FindAction(code);
    if (i == sizeof(actions) / sizeof(actions[0])) return;

    uint8_t cycles = requests && (code == LEFT || code == RIGHT) ? 2 : actions[i].count;
    MoveState_t move = actions[i].move;
    Face_Mode = actions[i].face;
    if (requests && g_move_ctrl.current_state == move && g_move_ctrl.target_repeats) {
        // 当前步态继续走，从剩余圈数接着算，最多保留两次动作。
        uint8_t remaining = g_move_ctrl.target_repeats - g_move_ctrl.completed_repeats;
        uint8_t total = remaining + requests * cycles;
        uint8_t limit = MAX_ACTION_BATCH * cycles;
        g_move_ctrl.completed_repeats = 0;
        g_move_ctrl.target_repeats = total < limit ? total : limit;
    } else {
        Move_Start_Continuous(move, requests ? requests * cycles : cycles);
    }
}

static void ShowFace(void)
{
    static const uint8_t *const faces[] = {
        Face_sleep, Face_stare, Face_happy, Face_mania,
        Face_very_happy, Face_eyes, Face_hello
    };
    static uint8_t displayed = 255;

    if (displayed != Face_Mode) {
        displayed = Face_Mode;
        OLED_ShowImage(0, 0, 128, 64, faces[displayed]);
        OLED_Update();
    }
}

// 探测命令只回包，走原串口，不加入动作队列。
static void ReplyToPing(UART_HandleTypeDef *uart, SerialInput *input)
{
    static uint8_t reply[] = "PONG\r\n";
    __disable_irq();
    uint8_t pending_reply = input->pong_pending;
    input->pong_pending = 0;
    __enable_irq();
    if (pending_reply && HAL_UART_Transmit_IT(uart, reply, sizeof(reply) - 1) == HAL_BUSY) {
        input->pong_pending = 1;
    }
}

void CubePilot_App_Init(void)
{
    // 先设中位脉宽，再开启 PWM。
    Servo_SetAngle1(90);
    Servo_SetAngle2(90);
    Servo_SetAngle3(90);
    Servo_SetAngle4(90);
    Servo_SetAngle5(90);
    Servo_Init();
    Move_Init();
    Face_Mode = 1;
    OLED_Init();
    HAL_UART_Receive_IT(&huart1, &inputs[0].byte, 1);
    HAL_UART_Receive_IT(&huart2, &inputs[1].byte, 1);
    HAL_UART_Receive_IT(&huart3, &voice_byte, 1);
}

void Smartdog_Process(void)
{
    __disable_irq();
    Command command = pending;
    uint8_t requests = pending_count;
    uint8_t voice = voice_command;
    pending = NONE;
    pending_count = 0;
    voice_command = 0;
    __enable_irq();

    uint32_t now = HAL_GetTick();
    if (command == STOP) {
        Stop();
    } else if (command >= JOY_LEFT) {
        static const Command directions[] = {LEFT, RIGHT, FORWARD, BACK};
        if (joystick_move == MOVE_IDLE) {
            Move_Stop();
        }
        // 摇杆只决定指令方向，动作与文本指令共用一张表。
        joystick_move = actions[FindAction(directions[command - JOY_LEFT])].move;
        joystick_time = now;
    } else if (IsAction(command)) {
        joystick_move = MOVE_IDLE;
        RunAction((uint8_t)command, requests);
    } else if (joystick_move != MOVE_IDLE && now - joystick_time >= JOY_TIMEOUT_MS) {
        Stop();
    } else if (joystick_move == MOVE_IDLE && voice) {
        RunAction(voice, 0);
    }

    // 摇杆换向等当前步态结束，同方向的刷新只更新时间。
    if (joystick_move != MOVE_IDLE && !Move_IsBusy()) {
        Face_Mode = 2;
        Move_Start_Continuous(joystick_move, 1);
    }
    Move_Process();
    ReplyToPing(&huart1, &inputs[0]);
    ReplyToPing(&huart2, &inputs[1]);
    ShowFace();
}
