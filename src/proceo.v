/*
 * Copyright (c) 2026 Jorge Gutierrez
 * SPDX-License-Identifier: Apache-2.0
 */
 
module proceo (
    input clk,
    input rst,
    input clear_rio,
    input write_ar,
    input read_ar,
    input write_mem,
    input read_mem,
    input start_cpu,
    input stop_cpu,
    input [7:0] rio_in,
    output run_cpu,
    output [7:0] rio_out
);

    localparam 
        T0 = 3'd0, 
        T1 = 3'd1, 
        T2 = 3'd2, 
        T3 = 3'd3, 
        T4 = 3'd4;

    wire [3:0] B;
    wire [15:0] D;

    reg S;
    reg [2:0] SC;
    reg [3:0] PC;
    reg [3:0] AR;
    reg [7:0] IR;
    reg [7:0] DR;
    reg [7:0] AC;
    reg [7:0] RIO;

    reg [7:0] mem [15:0];

    assign B = IR[3:0];

    decoder_4_16 op_decode (
        .a(IR[7]), 
        .b(IR[6]), 
        .c(IR[5]),
        .d(IR[4]),
        .D(D)
    );

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            S <= 0;
            SC <= 0;
            PC <= 0;
            AR <= 0;
            IR <= 0;
            DR <= 0;
            AC <= 0;
            RIO <= 0;
        end else begin 
            S <= (start_cpu & ~S) | (~stop_cpu & S);
            if (S == 1'b0) begin
                if (clear_rio == 1'b1) begin
                    RIO <= 0;
                end
                else if (rio_in != 0) begin
                    RIO <= rio_in | RIO;
                end
                else if (write_ar == 1'b1) begin
                    AR <= RIO[3:0];
                end
                else if (read_ar == 1'b1) begin
                    RIO <= {4'b0, AR};
                end
                else if (write_mem == 1'b1) begin
                    mem[AR] <= RIO;
                end
                else if (read_mem == 1'b1) begin
                    RIO <= mem[AR];
                end
            end else begin
                if (
                    (SC == T4 && (
                        (D[0] == 1 && (B[0] == 1 || B[1] == 1)) ||
                        (D[1] == 1) ||
                        (D[2] == 1) ||
                        (D[3] == 1) ||
                        (D[4] == 1) ||
                        (D[5] == 1) ||
                        (D[6] == 1) ||
                        (D[7] == 1) ||
                        (D[8] == 1) ||
                        (D[9] == 1) ||
                        (D[10] == 1) ||
                        (D[11] == 1 && (B[0] == 1)) ||
                        (D[12] == 1 && (B[0] == 1 || B[2] == 1 )) ||
                        (D[13] == 1 && (B[0] == 1 || B[1] == 1 | B[2] == 1 | B[3] == 1)) 
                    ))
                ) begin
                    SC <= 0;
                end else begin
                    SC <= SC + 1;
                end

                case (SC)
                    T0: begin
                        AR <= PC;
                    end
                    T1: begin
                        IR <= mem[AR];
                        PC <= PC + 1;
                    end
                    T2: begin
                        AR <= IR [3:0];
                    end
                    T3: begin
                        if (D[1] == 1 || 
                            D[3] == 1 || 
                            D[4] == 1 || 
                            D[5] == 1 ||
                            D[6] == 1 ||
                            D[7] == 1 ||
                            D[8] == 1
                        ) begin
                            DR <= mem[AR];
                        end
                    end
                    T4: begin
                        if (D[0] == 1 && B[0] == 1) begin
                            S <= 0;
                        end
                        if (D[1] == 1) begin
                            AC <= DR;
                        end
                        if (D[2] == 1) begin
                            mem[AR] <= AC;
                        end
                        if (D[3] == 1) begin
                            AC <= AC + DR;
                        end
                        if (D[4] == 1) begin
                            AC <= AC - DR;
                        end
                        if (D[5] == 1) begin
                            AC <= AC & DR;
                        end
                        if (D[6] == 1) begin
                            AC <= AC | DR;
                        end
                        if (D[7] == 1) begin
                            AC <= AC ^ DR;
                        end
                        if (D[8] == 1) begin
                            AC <= AC ~^ DR;
                        end
                        if (D[9] == 1) begin
                            PC <= AR;
                        end
                        if (D[10] == 1) begin
                            if (AC == 0) begin
                                PC <= AR;
                            end
                        end
                        if (D[11] == 1) begin
                            if (B[0] == 1) begin
                                RIO <= AC;
                            end
                        end
                        if (D[12] == 1) begin
                            if (B[0] == 1) begin
                                AC <= AC + 1;
                            end
                            if (B[2] == 1 && AC == 0) begin
                                PC <= PC + 1;
                            end
                        end
                        if (D[13] == 1) begin
                            if (B[0] == 1) begin
                                AC <= ~AC;
                            end
                            else if (B[1] == 1) begin
                                AC <= {AC[0], AC[7:1]};
                            end
                            else if (B[2] == 1) begin
                                AC <= {AC[6:0], AC[7]};
                            end
                            else if (B[3] == 1) begin
                                AC <= 0;
                            end
                        end
                    end
                    default: begin
                    end
                endcase

            end
        end
    end

    assign run_cpu = S;
    assign rio_out = RIO;

endmodule

module decoder_4_16 (
    input  a, b, c, d,
    output [15:0] D
);

    assign D[0] = ~a & ~b & ~c & ~d;
    assign D[1] = ~a & ~b & ~c &  d;
    assign D[2] = ~a & ~b &  c & ~d;
    assign D[3] = ~a & ~b &  c &  d;
    assign D[4] = ~a &  b & ~c & ~d;
    assign D[5] = ~a &  b & ~c &  d;
    assign D[6] = ~a &  b &  c & ~d;
    assign D[7] = ~a &  b &  c &  d;
    assign D[8] =  a & ~b & ~c & ~d;
    assign D[9] =  a & ~b & ~c &  d;
    assign D[10] =  a & ~b &  c & ~d;
    assign D[11] =  a & ~b &  c &  d;
    assign D[12] =  a &  b & ~c & ~d;
    assign D[13] =  a &  b & ~c &  d;
    assign D[14] =  a &  b &  c & ~d;
    assign D[15] =  a &  b &  c &  d;

endmodule