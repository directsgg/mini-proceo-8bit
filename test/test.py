# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles


CTRL_CLEAR_RIO = 1 << 0
CTRL_WRITE_AR = 1 << 1
CTRL_READ_AR = 1 << 2
CTRL_WRITE_MEM = 1 << 3
CTRL_READ_MEM = 1 << 4
CTRL_START_CPU = 1 << 5
CTRL_STOP_CPU = 1 << 6

OP_HALT = 0x0
OP_LOAD = 0x1
OP_STORE = 0x2
OP_ADD = 0x3
OP_SUB = 0x4
OP_AND = 0x5
OP_OR = 0x6
OP_XOR = 0x7
OP_XNOR = 0x8
OP_JUMP = 0x9
OP_JZ = 0xA
OP_OUT = 0xB
OP_CONTROL = 0xC
OP_SPECIAL = 0xD


def cpu_run(dut):
    return (int(dut.uio_out.value) >> 7) & 0x1


async def reset_dut(dut):
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


async def clear_rio(dut):
    dut.ui_in.value = 0
    dut.uio_in.value = CTRL_CLEAR_RIO
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)


async def write_rio(dut, value):
    await clear_rio(dut)
    if value == 0:
        return
    dut.ui_in.value = value
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)
    dut.ui_in.value = 0
    await ClockCycles(dut.clk, 1)


async def write_address(dut, addr):
    await write_rio(dut, addr)
    dut.uio_in.value = CTRL_WRITE_AR
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)


async def write_memory(dut, addr, value):
    if not 0 <= addr < 16:
        raise AssertionError(f"Dirección fuera del rango de memoria del CPU: 0x{addr:02X}")
    await write_address(dut, addr)
    await write_rio(dut, value)
    dut.uio_in.value = CTRL_WRITE_MEM
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)


async def read_memory(dut, addr):
    if not 0 <= addr < 16:
        raise AssertionError(f"Dirección fuera del rango de memoria del CPU: 0x{addr:02X}")
    await write_address(dut, addr)
    dut.uio_in.value = CTRL_READ_MEM
    await ClockCycles(dut.clk, 1)
    await ClockCycles(dut.clk, 1)
    value = int(dut.uo_out.value)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)
    return value


async def program_memory(dut, memory_map):
    for addr, value in sorted(memory_map.items()):
        await write_memory(dut, addr, value)


async def start_cpu(dut):
    dut.uio_in.value = CTRL_START_CPU
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)
    assert cpu_run(dut) == 1, "CPU no arrancó correctamente"


async def stop_cpu(dut):
    dut.uio_in.value = CTRL_STOP_CPU
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)
    assert cpu_run(dut) == 0, "CPU no se detuvo correctamente"


async def run_until_halt(dut, max_cycles=200):
    for _ in range(max_cycles):
        if cpu_run(dut) == 0:
            return
        await ClockCycles(dut.clk, 1)
    raise AssertionError(f"El CPU no llegó a halt antes de {max_cycles} ciclos")


async def wait_for_idle(dut, cycles=3):
    await ClockCycles(dut.clk, cycles)


async def run_program(dut, program, max_cycles=250):
    await reset_dut(dut)
    await program_memory(dut, program)
    await start_cpu(dut)
    await run_until_halt(dut, max_cycles=max_cycles)


@cocotb.test()
async def test_reset_and_register_state(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut._log.info("Verificando reset y estado interno del CPU")
    assert int(dut.uo_out.value) == 0
    assert cpu_run(dut) == 0

    await write_rio(dut, 0xAA)
    assert int(dut.uo_out.value) == 0xAA
    await write_memory(dut, 0x0A, 0x55)
    assert await read_memory(dut, 0x0A) == 0x55


@cocotb.test()
async def test_basic_program_load_add_out(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut._log.info("Ejecutando programa base: LOAD, ADD, OUT, HALT")
    program = {
        0x00: 0x1A,
        0x01: 0x3B,
        0x02: 0xB1,
        0x03: 0x01,
        0x0A: 0x05,
        0x0B: 0x03,
    }
    await program_memory(dut, program)

    await start_cpu(dut)
    await run_until_halt(dut, max_cycles=200)
    assert int(dut.uo_out.value) == 0x08, "El programa LOAD + ADD + OUT debe producir 5 + 3 = 8"


@cocotb.test()
async def test_branch_and_jump_control_flow(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut._log.info("Verificando flujo de control: JZ tomado")
    program = {
        0x00: 0x1A,
        0x01: 0xAD,
        0x02: 0x1B,
        0x03: 0x01,
        0x0A: 0x00,
        0x0B: 0x55,
        0x0D: 0xB1,
        0x0E: 0x01,
    }
    await program_memory(dut, program)

    await start_cpu(dut)
    await run_until_halt(dut, max_cycles=200)
    assert int(dut.uo_out.value) == 0x00, "La rama condicional debe saltar y producir 0 en OUT"


@cocotb.test()
async def test_store_and_sub_instruction(dut):
    dut._log.info("Verificando STORE y SUB con resultado normal y aritmética modular")
    program = {
        0x00: 0x1A,
        0x01: 0x2C,
        0x02: 0x1B,
        0x03: 0x4C,
        0x04: 0xB1,
        0x05: 0x01,
        0x0A: 0x09,
        0x0B: 0x04,
    }
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await run_program(dut, program)

    result = int(dut.uo_out.value)
    stored_value = await read_memory(dut, 0x0C)
    assert stored_value == 0x09
    assert result == 0xFB, "SUB debe producir 0x04 - 0x09 = 0xFB en 8 bits"


@cocotb.test()
async def test_unconditional_jump(dut):
    dut._log.info("Verificando JUMP y que el camino no tomado no modifique AC")
    program = {
        0x00: 0x98,
        0x01: 0x1A,
        0x02: 0xB1,
        0x03: 0x01,
        0x08: 0x1B,
        0x09: 0xB1,
        0x0A: 0x11,
        0x0B: 0x22,
        0x0C: 0x01,
    }
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await run_program(dut, program)

    assert int(dut.uo_out.value) == 0x22


@cocotb.test()
async def test_increment_and_conditional_skip(dut):
    dut._log.info("Verificando INC, skip tomado y skip no tomado")
    program = {
        0x00: 0x1A,
        0x01: 0xC1,
        0x02: 0xB1,
        0x03: 0xC4,
        0x04: 0x1C,
        0x05: 0x1B,
        0x06: 0xC4,
        0x07: 0x1C,
        0x08: 0xB1,
        0x09: 0x01,
        0x0A: 0xFF,
        0x0B: 0x12,
        0x0C: 0x33,
    }
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await run_program(dut, program)

    assert int(dut.uo_out.value) == 0x33, "El skip debe omitir LOAD cuando AC es cero y ejecutar el camino no tomado cuando no lo es"


@cocotb.test()
async def test_special_rotate_and_clear(dut):
    dut._log.info("Verificando NOT, rotación derecha, rotación izquierda y CLEAR")
    program = {
        0x00: 0x1A,
        0x01: 0xD2,
        0x02: 0xB1,
        0x03: 0xD4,
        0x04: 0xB1,
        0x05: 0xD8,
        0x06: 0xB1,
        0x07: 0x01,
        0x0A: 0x81,
    }
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await run_program(dut, program)

    assert int(dut.uo_out.value) == 0x00


@cocotb.test()
async def test_alu_and_bitwise_instruction_coverage(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut._log.info("Cobertura funcional del ALU y instrucciones de bit-manipulación")
    program = {
        0x00: 0x1A,
        0x01: 0x5B,
        0x02: 0x6C,
        0x03: 0x7D,
        0x04: 0x8A,
        0x05: 0xD1,
        0x06: 0xB1,
        0x07: 0x01,
        0x0A: 0x05,
        0x0B: 0x0F,
        0x0C: 0xF0,
        0x0D: 0x0A,
    }
    await program_memory(dut, program)

    await start_cpu(dut)
    await run_until_halt(dut, max_cycles=250)
    assert int(dut.uo_out.value) == 0xFA, "La secuencia ALU debe producir 0xFA tras AND/OR/XOR/XNOR/NOT"

    dut._log.info("Cobertura funcional evaluada con instrucciones de LOAD, AND, OR, XOR, XNOR, NOT, OUT y HALT")


@cocotb.test()
async def test_start_stop_toggle(dut):
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    await reset_dut(dut)

    dut._log.info("Verificando la lógica de arranque/parada del CPU")
    program = {
        0x00: 0x1A,
        0x01: 0xB1,
        0x02: 0x01,
        0x0A: 0x2A,
    }
    await program_memory(dut, program)

    await start_cpu(dut)
    await run_until_halt(dut, max_cycles=120)
    assert int(dut.uo_out.value) == 0x2A, "La salida final del programa debe corresponder al valor cargado en memoria"

    await wait_for_idle(dut, 3)
    await stop_cpu(dut)
    assert cpu_run(dut) == 0, "El estado run debe quedar en 0 tras la señal de parada"

    await wait_for_idle(dut, 2)
    dut.uio_in.value = CTRL_START_CPU
    await ClockCycles(dut.clk, 1)
    dut.uio_in.value = 0
    await ClockCycles(dut.clk, 1)
    assert cpu_run(dut) == 1, "Debe poder reanudar la ejecución desde un estado detenido"
