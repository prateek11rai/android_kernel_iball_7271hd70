# build: the last Ubuntu whose ARM compiler, GCC 4.9.3, suits this old kernel. study: reads the finished kernel.
FROM ubuntu:16.04 AS build
RUN apt-get update -q && apt-get install -y -q --no-install-recommends make gcc libc6-dev bc perl python gcc-arm-none-eabi xz-utils lzop kmod

FROM debian:bookworm-slim AS study
RUN apt-get update -q && apt-get install -y -q --no-install-recommends python3 llvm
