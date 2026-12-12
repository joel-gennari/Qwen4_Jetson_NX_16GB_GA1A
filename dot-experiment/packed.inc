#pragma unroll
    for (int j = 0; j < 4; ++j) {
        const int nibble = bq1->qh[2*iqs + j/2] >> (4 * (j % 2));
        const int2 coeff = iq1m_packed[qs[j] | ((nibble & 15) << 8)];
        const int u0 = get_int_b4(bq8_1[iqs].qs, 2*j);
        const int u1 = get_int_b4(bq8_1[iqs].qs, 2*j + 1);
        sumi[j/2] = ggml_cuda_dp4a(coeff.x, u0, sumi[j/2]);
        sumi[j/2] = ggml_cuda_dp4a(coeff.y, u1, sumi[j/2]);
    }
