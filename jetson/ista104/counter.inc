            // Host dispatch observes graph construction, not every replay.
            // Record each five-position shape once. Never inspect data or names.
            if constexpr (type == GGML_TYPE_Q8_0 || type == GGML_TYPE_IQ4_XS) {
                if (!ids) {
                    using shape104 = std::array<int, 18>;
                    const shape104 key = {
                        int(type), ncols_x, nrows_x, c_ncols_dst, stride_row_x, stride_col_y,
                        stride_col_dst, nchannels_x, nchannels_y, nchannels_dst, nsamples_x, nsamples_dst,
                        int(dims.first.x), int(dims.first.y), int(dims.first.z),
                        int(dims.second.x), int(dims.second.y), int(dims.second.z)
                    };
                    static std::mutex lock;
                    static shape104 shapes[16] = {};
                    static int count = 0;
                    std::lock_guard<std::mutex> guard(lock);
                    if (count <= 16) {
                        int i = 0;
                        while (i < count && shapes[i] != key) ++i;
                        if (i == count) {
                            if (count == 16) {
                                std::fprintf(stderr, "ISTA_DENSE104 overflow\n");
                            } else {
                                shapes[count] = key;
                                std::fprintf(stderr, "ISTA_DENSE104 %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d\n",
                                    key[0],key[1],key[2],key[3],key[4],key[5],key[6],key[7],key[8],
                                    key[9],key[10],key[11],key[12],key[13],key[14],key[15],key[16],key[17]);
                            }
                            ++count;
                        }
                    }
                }
            }
