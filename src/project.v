/*
 * Copyright (c) 2024 Jorge Gutierrez
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_directsgg_mini_proceo_8bit (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  wire rst, start_cpu, stop_cpu, run_cpu, clear_rio, write_ar, read_ar, write_mem, read_mem;
  assign rst = ~rst_n;
  // All output pins must be assigned. If not used, assign to 0.
//   assign uo_out  = ui_in + uio_in;  // Example: ou_out is the sum of ui_in and uio_in
  assign uio_out[6:0] = 0;
  assign uio_oe = 8'b10000000;
  assign clear_rio = uio_in[0];
  assign write_ar = uio_in[1];
  assign read_ar = uio_in[2];
  assign write_mem = uio_in[3];
  assign read_mem = uio_in[4];
  assign start_cpu = uio_in[5];
  assign stop_cpu = uio_in[6];
  assign uio_out[7] = run_cpu;

  proceo my_prc (
      .clk(clk),
      .rst(rst),
      .clear_rio(clear_rio),
      .write_ar(write_ar),
      .read_ar(read_ar),
      .write_mem(write_mem),
      .read_mem(read_mem),
      .start_cpu(start_cpu),
      .stop_cpu(stop_cpu),
      .run_cpu(run_cpu),
      .rio_in(ui_in),
      .rio_out(uo_out)
  );

  // List all unused inputs to prevent warnings
  wire _unused = &{ena, uio_in[7], 1'b0};

endmodule
