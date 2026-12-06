/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Main program body
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include "lcd_i2c.c"
#include <stdio.h>
#include "string.h"
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */

/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */

/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
I2C_HandleTypeDef hi2c1;
I2C_HandleTypeDef hi2c2;

UART_HandleTypeDef huart1;
UART_HandleTypeDef huart2;

/* USER CODE BEGIN PV */

/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
static void MX_GPIO_Init(void);
static void MX_I2C1_Init(void);
static void MX_USART1_UART_Init(void);
static void MX_USART2_UART_Init(void);
static void MX_I2C2_Init(void);
/* USER CODE BEGIN PFP */

/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */
void displayOutput_UART2()
{
  char msg2[] = "UART2 OK\r\n";

  HAL_UART_Transmit(&huart2,
                      (uint8_t *)msg2,
                      sizeof(msg2) - 1,
                      1000);
    HAL_Delay(1000);
}
void displayOutput_UART1()
{
  char msg2[] = "UART1 OK\r\n";

  HAL_UART_Transmit(&huart1,
                      (uint8_t *)msg2,
                      sizeof(msg2) - 1,
                      1000);
    HAL_Delay(1000);
}
#define RX_BUFFER_SIZE 128
/* USER CODE BEGIN PV */
uint8_t rx2_byte;
char rx2_buffer[RX_BUFFER_SIZE];          // line being received
char rx2_line[RX_BUFFER_SIZE];            // completed line
volatile uint16_t rx2_index = 0;
volatile uint8_t rx2_ready = 0;
/* USER CODE END PV */
void UART2_Receive_And_SendToLCD(void)
{
    // restart reception if it ever stopped
    if (huart2.RxState == HAL_UART_STATE_READY)
        HAL_UART_Receive_IT(&huart2, &rx2_byte, 1);

    /*if (rx2_ready)
    {
        char line[17];
        snprintf(line, sizeof(line), "%-16.16s", rx2_line); // pad to clear old text
        rx2_ready = 0;

        LCD_SetCursor(0, 0);
        LCD_SendString(line);
    }*/
   if (rx2_ready)
    {
        char text[33], line1[17], line2[17];

        snprintf(text, sizeof(text), "%-32.32s", rx2_line);   // pad/cut to 32
        snprintf(line1, sizeof(line1), "%.16s", text);
        snprintf(line2, sizeof(line2), "%.16s", text + 16);
        rx2_ready = 0;

        LCD_SetCursor(0, 0);
        LCD_SendString(line1);
        LCD_SetCursor(0, 1);
        LCD_SendString(line2);
    }
}
//init velocity
static uint8_t  rx_byte;            /* single byte received by IT */
static uint8_t  frame[9];
static uint8_t  idx = 0;
 
static volatile uint8_t  data_ready = 0;
static volatile uint16_t lidar_dist = 0;   /* cm */
static volatile uint16_t lidar_str  = 0;
static volatile float    lidar_temp = 0;   /* deg C */

volatile uint32_t rx_count = 0;
volatile uint32_t err_count = 0;
volatile uint32_t frame_ok = 0;
volatile uint32_t frame_bad = 0;
uint8_t last[9];

static uint16_t previousDistance = 0;
static uint32_t previousTime = 0;
static uint8_t firstRun = 1;


#define MIN_STRENGTH 100
//init velocity
static void tfmini_feed(uint8_t b)
{
    /* sync on two 0x59 header bytes */
    if (idx == 0 && b != 0x59) return;
    if (idx == 1 && b != 0x59) { idx = 0; return; }
 
    frame[idx++] = b;
 
    if (idx == 9) {
        idx = 0;
        uint8_t sum = 0;
        for (int i = 0; i < 8; i++) sum += frame[i];
 
        if (sum == frame[8]) {
            lidar_dist = frame[2] | (frame[3] << 8);
            lidar_str  = frame[4] | (frame[5] << 8);
            lidar_temp = (frame[6] | (frame[7] << 8)) / 8.0f - 256.0f;
            data_ready = 1;
        }
    }
}
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART1) {
        rx_count++;
        tfmini_feed(rx_byte);
        HAL_UART_Receive_IT(&huart1, &rx_byte, 1);
    }
    else if (huart->Instance == USART2)
    {
        if (rx2_byte == '\n')
        {
            rx2_buffer[rx2_index] = '\0';
            if (rx2_index > 0 && !rx2_ready)
            {
                strcpy(rx2_line, rx2_buffer);
                rx2_ready = 1;
            }
            rx2_index = 0;
        }
        else if (rx2_byte != '\r' && rx2_index < RX_BUFFER_SIZE - 1)
        {
            rx2_buffer[rx2_index++] = rx2_byte;
        }
        HAL_UART_Receive_IT(&huart2, &rx2_byte, 1);
    }
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART1) {
        err_count++;
        __HAL_UART_CLEAR_OREFLAG(huart);
        __HAL_UART_CLEAR_FEFLAG(huart);
        __HAL_UART_CLEAR_NEFLAG(huart);
        HAL_UART_Receive_IT(&huart1, &rx_byte, 1);
    }
    else if (huart->Instance == USART2)
        HAL_UART_Receive_IT(&huart2, &rx2_byte, 1);
}

double calculateVelocity_laiGan_raXa_vatTheDungyen_khongPhatHienVatThe(uint16_t distance,uint16_t strength)
{
    uint32_t currentTime = HAL_GetTick();

    

    if (firstRun)
    {
        previousDistance = distance;
        previousTime = currentTime;
        firstRun = 0;
        return 0.0f;
    }

    uint32_t deltaTime = currentTime - previousTime;

    if (deltaTime == 0)
        return 0.0f;
    uint16_t velocity=0;
    if (strength < MIN_STRENGTH  || distance == 0)
    {
        //logging for debuging the calculate
        char velocityMsg[200];
        /*int len =snprintf(velocityMsg, sizeof(velocityMsg),
                               "=== KO THẤY vật thể nào chuyển động !!! ===\r\n");
        */
       int len =snprintf(velocityMsg, sizeof(velocityMsg),
                               "0 cm/s \n");
        HAL_UART_Transmit(&huart2,
                                  (uint8_t *)velocityMsg,
                                  len,
                                  1000);
        //output lcd i2c
        //LCD_SendString("0 cm/s");
        
        //LCD_SendString("0 cm/s"); 
        //char msg[40];
        //int len3 = sprintf(msg, "0 cm/s \n");
        //AL_UART_Transmit(&huart3, (uint8_t*)msg, len3, 100);
        //HAL_Delay(200);
        //reset previousTime in this case:
        previousTime = currentTime;
        return 0.0f;
    }
    if(distance == previousDistance)
    {
      //logging for debuging the calculate
        char velocityMsg[200];
        /*int len =snprintf(velocityMsg, sizeof(velocityMsg),
                               "At calculateVelocity previousDistance: == currentDistance:  %.1d , detalTime: %lu  \r\n === calculated_velocity: 0 cm.s === phát hiện Vật thể ĐỨNG YÊN ở khoảng cách %.1d !!! ===\r\n",
                               distance,deltaTime,distance);
        */
       int len =snprintf(velocityMsg, sizeof(velocityMsg),
                               "0 cm/s \n");
        HAL_UART_Transmit(&huart2,
                                  (uint8_t *)velocityMsg,
                                  len,
                                  1000);

        //output lcd  i2c
        //LCD_SendString("0 cm/s"); 
        //char msg[40];
        //int len3 = sprintf(msg, "0 cm/s \n");
        //HAL_UART_Transmit(&huart3, (uint8_t*)msg, len3, 100);
        //HAL_Delay(200);
        //LCD_SendString("0 cm/s");
        //reset previousTime in this case:
        previousTime = currentTime;
        return 0.0f;
    }
    if(distance < previousDistance)
    {
         int32_t  deltaDistance =
        (int32_t )distance - (int32_t )previousDistance;

        int32_t convertedPositiveDeltaDistance=(-1)*deltaDistance;
      // mm/ms = m/s
        velocity = ((float)( convertedPositiveDeltaDistance * 1000)) / (float)deltaTime;

        uint16_t  oldPreviousDistance=previousDistance;
        previousDistance = distance;
        previousTime = currentTime;

        //logging for debuging the calculate
        char velocityMsg[200];
        /*int len =snprintf(velocityMsg, sizeof(velocityMsg),
                               "At calculateVelocity previousDistance: %.1d , currentDistance:  %.1d , deltaDistance: %ld   / detalTime: %lu  \r\n === calculated_velocity: -%.1d cm/s === Vật thể LẠI GẦN !!! ===\r\n",
                               oldPreviousDistance,distance,deltaDistance,deltaTime,velocity);
        */
        int len =snprintf(velocityMsg, sizeof(velocityMsg),
                               "-%.1d cm/s \n", velocity);
        HAL_UART_Transmit(&huart2,
                                  (uint8_t *)velocityMsg,
                                  len,
                                  1000);
            
        //output lcd i2c
        /*char buffer[20];
        snprintf(buffer, sizeof(buffer), "-%.1d", velocity);
        LCD_SendString(buffer);*/
        //char msg[40];
        //int len3 = sprintf(msg, "-%.1d cm/s \n", velocity);
        //HAL_UART_Transmit(&huart3, (uint8_t*)msg, len3, 100);
        //HAL_Delay(200);

        return velocity;
    }
    else
    {
        //uint16_t k thể thực hiện phép toán ra kết quả âm nên ta dùng int32_t 
        uint16_t  deltaDistance =
        (int32_t )distance - (int32_t )previousDistance;

    // mm/ms = m/s
        velocity = ((float)( deltaDistance * 1000)) / (float)deltaTime;

        uint16_t  oldPreviousDistance=previousDistance;
        previousDistance = distance;
        previousTime = currentTime;

        //logging for debuging the calculate
        char velocityMsg[200];
        /*int len =snprintf(velocityMsg, sizeof(velocityMsg),
                                  "At calculateVelocity previousDistance: %.1d , currentDistance:  %.1d , deltaDistance: %.1d / detalTime: %lu  \r\n === calculated_velocity: +%.1d cm/s === Vật thể RA XA !!! === \r\n",
                                  oldPreviousDistance,distance,deltaDistance,deltaTime,velocity);
        */
        int len =snprintf(velocityMsg, sizeof(velocityMsg),
                                  "+%.1d cm/s \n", velocity);
        HAL_UART_Transmit(&huart2,(uint8_t *)velocityMsg,
                                      len,
                                      1000);
        //output lcd i2c
        /*char buffer[20];
        snprintf(buffer, sizeof(buffer), "+%.1d", velocity);
        LCD_SendString(buffer);*/
        /*char msg[40];
        int len3 = sprintf(msg, "+%.1d cm/s \n", velocity);
        HAL_UART_Transmit(&huart3, (uint8_t*)msg, len3, 100);
        */
        //HAL_Delay(200);

        return velocity;
    }
    //ending logging for debugging the calculate

    
}
/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */

  /* USER CODE END 1 */

  /* MCU Configuration--------------------------------------------------------*/

  /* Reset of all peripherals, Initializes the Flash interface and the Systick. */
  HAL_Init();

  /* USER CODE BEGIN Init */

  /* USER CODE END Init */

  /* Configure the system clock */
  SystemClock_Config();

  /* USER CODE BEGIN SysInit */

  /* USER CODE END SysInit */

  /* Initialize all configured peripherals */
  MX_GPIO_Init();
  MX_I2C1_Init();
  MX_USART1_UART_Init();
  MX_USART2_UART_Init();
  MX_I2C2_Init();
  /* USER CODE BEGIN 2 */
  //LCD_Init(&hi2c1);
  HAL_UART_Receive_IT(&huart1, &rx_byte, 1);
  HAL_UART_Receive_IT(&huart2, &rx2_byte, 1);   // add this
  char msg[100];
  LCD_Init(&hi2c2);
  /*LCD_SetCursor(0, 0);
  LCD_Print32("Hello from STM32 I2C1 LCD1602!");
  LCD_SetCursor(1, 0);
  LCD_SendString("Hello from STM32 I2C1 LCD1602!");*/
    /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  uint32_t last_tx = 0;

  while (1)
  {
      if (HAL_GetTick() - last_tx >= 840)
      {
          last_tx = HAL_GetTick();

          if (data_ready)
          {
              data_ready = 0;
              /*int len = snprintf(msg, sizeof(msg),
                                "Dist: %u cm | Str: %u | Temp: %.1f C\r\n",
                                lidar_dist, lidar_str, lidar_temp);
              HAL_UART_Transmit(&huart2, (uint8_t *)msg, len, 100);*/
              calculateVelocity_laiGan_raXa_vatTheDungyen_khongPhatHienVatThe(lidar_dist, lidar_str);
          }
          else
          {
              int len = snprintf(msg, sizeof(msg), "no new data from lidar yet\r\n");
              HAL_UART_Transmit(&huart2, (uint8_t *)msg, len, 100);
          }
      }

      UART2_Receive_And_SendToLCD();   // runs continuously
  }
  while (1)
  {
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
    /*LCD_SetCursor(0, 0);
    LCD_Print32("Hello from STM32 I2C1 LCD1602!");
    LCD_SetCursor(1, 0);
    LCD_SendString("!!!!!!!!!!!!!!!");*/
    if (data_ready) {
            data_ready = 0;
            int len = snprintf(msg, sizeof(msg),
                               "Dist: %u cm | Str: %u | Temp: %.1f C\r\n",
                               lidar_dist, lidar_str, lidar_temp);
            HAL_UART_Transmit(&huart2, (uint8_t *)msg, len, 100);
            
            uint16_t simple_velocity=calculateVelocity_laiGan_raXa_vatTheDungyen_khongPhatHienVatThe(lidar_dist,lidar_str);
    
    }   
    else
    {
      sprintf(msg,"no new data from lidar yet \r\n");
      HAL_UART_Transmit(&huart2,
                              (uint8_t*)msg,
                              strlen(msg),
                              HAL_MAX_DELAY);
    }
  
    HAL_Delay(840);
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration
  * @retval None
  */
void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  /** Initializes the RCC Oscillators according to the specified parameters
  * in the RCC_OscInitTypeDef structure.
  */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSI;
  RCC_OscInitStruct.HSIState = RCC_HSI_ON;
  RCC_OscInitStruct.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_NONE;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the CPU, AHB and APB buses clocks
  */
  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK|RCC_CLOCKTYPE_SYSCLK
                              |RCC_CLOCKTYPE_PCLK1|RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_HSI;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV1;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_0) != HAL_OK)
  {
    Error_Handler();
  }
}

/**
  * @brief I2C1 Initialization Function
  * @param None
  * @retval None
  */
static void MX_I2C1_Init(void)
{

  /* USER CODE BEGIN I2C1_Init 0 */

  /* USER CODE END I2C1_Init 0 */

  /* USER CODE BEGIN I2C1_Init 1 */

  /* USER CODE END I2C1_Init 1 */
  hi2c1.Instance = I2C1;
  hi2c1.Init.ClockSpeed = 100000;
  hi2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
  hi2c1.Init.OwnAddress1 = 0;
  hi2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
  hi2c1.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
  hi2c1.Init.OwnAddress2 = 0;
  hi2c1.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
  hi2c1.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;
  if (HAL_I2C_Init(&hi2c1) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN I2C1_Init 2 */

  /* USER CODE END I2C1_Init 2 */

}

/**
  * @brief I2C2 Initialization Function
  * @param None
  * @retval None
  */
static void MX_I2C2_Init(void)
{

  /* USER CODE BEGIN I2C2_Init 0 */

  /* USER CODE END I2C2_Init 0 */

  /* USER CODE BEGIN I2C2_Init 1 */

  /* USER CODE END I2C2_Init 1 */
  hi2c2.Instance = I2C2;
  hi2c2.Init.ClockSpeed = 100000;
  hi2c2.Init.DutyCycle = I2C_DUTYCYCLE_2;
  hi2c2.Init.OwnAddress1 = 0;
  hi2c2.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
  hi2c2.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
  hi2c2.Init.OwnAddress2 = 0;
  hi2c2.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
  hi2c2.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;
  if (HAL_I2C_Init(&hi2c2) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN I2C2_Init 2 */

  /* USER CODE END I2C2_Init 2 */

}

/**
  * @brief USART1 Initialization Function
  * @param None
  * @retval None
  */
static void MX_USART1_UART_Init(void)
{

  /* USER CODE BEGIN USART1_Init 0 */

  /* USER CODE END USART1_Init 0 */

  /* USER CODE BEGIN USART1_Init 1 */

  /* USER CODE END USART1_Init 1 */
  huart1.Instance = USART1;
  huart1.Init.BaudRate = 115200;
  huart1.Init.WordLength = UART_WORDLENGTH_8B;
  huart1.Init.StopBits = UART_STOPBITS_1;
  huart1.Init.Parity = UART_PARITY_NONE;
  huart1.Init.Mode = UART_MODE_TX_RX;
  huart1.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart1.Init.OverSampling = UART_OVERSAMPLING_16;
  if (HAL_UART_Init(&huart1) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN USART1_Init 2 */

  /* USER CODE END USART1_Init 2 */

}

/**
  * @brief USART2 Initialization Function
  * @param None
  * @retval None
  */
static void MX_USART2_UART_Init(void)
{

  /* USER CODE BEGIN USART2_Init 0 */

  /* USER CODE END USART2_Init 0 */

  /* USER CODE BEGIN USART2_Init 1 */

  /* USER CODE END USART2_Init 1 */
  huart2.Instance = USART2;
  huart2.Init.BaudRate = 115200;
  huart2.Init.WordLength = UART_WORDLENGTH_8B;
  huart2.Init.StopBits = UART_STOPBITS_1;
  huart2.Init.Parity = UART_PARITY_NONE;
  huart2.Init.Mode = UART_MODE_TX_RX;
  huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart2.Init.OverSampling = UART_OVERSAMPLING_16;
  if (HAL_UART_Init(&huart2) != HAL_OK)
  {
    Error_Handler();
  }
  /* USER CODE BEGIN USART2_Init 2 */

  /* USER CODE END USART2_Init 2 */

}

/**
  * @brief GPIO Initialization Function
  * @param None
  * @retval None
  */
static void MX_GPIO_Init(void)
{
  /* USER CODE BEGIN MX_GPIO_Init_1 */

  /* USER CODE END MX_GPIO_Init_1 */

  /* GPIO Ports Clock Enable */
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();

  /* USER CODE BEGIN MX_GPIO_Init_2 */

  /* USER CODE END MX_GPIO_Init_2 */
}

/* USER CODE BEGIN 4 */

/* USER CODE END 4 */

/**
  * @brief  This function is executed in case of error occurrence.
  * @retval None
  */
void Error_Handler(void)
{
  /* USER CODE BEGIN Error_Handler_Debug */
  /* User can add his own implementation to report the HAL error return state */
  __disable_irq();
  while (1)
  {
  }
  /* USER CODE END Error_Handler_Debug */
}
#ifdef USE_FULL_ASSERT
/**
  * @brief  Reports the name of the source file and the source line number
  *         where the assert_param error has occurred.
  * @param  file: pointer to the source file name
  * @param  line: assert_param error line source number
  * @retval None
  */
void assert_failed(uint8_t *file, uint32_t line)
{
  /* USER CODE BEGIN 6 */
  /* User can add his own implementation to report the file name and line number,
     ex: printf("Wrong parameters value: file %s on line %d\r\n", file, line) */
  /* USER CODE END 6 */
}
#endif /* USE_FULL_ASSERT */
