/*
 * sysdiag.c - System Diagnostics Tool for Radiant RFLang
 * ------------------------------------------------------
 * Collects and prints system information:
 *   - Operating system
 *   - CPU cores
 *   - Memory
 *   - Disk usage
 *
 * Compile: gcc sysdiag.c -o sysdiag
 * Usage:   ./sysdiag
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(_WIN32) || defined(_WIN64)
#include <windows.h>
#include <sysinfoapi.h>
#include <direct.h>
#else
#include <unistd.h>
#include <sys/utsname.h>
#include <sys/statvfs.h>
#endif

// ---------------- OS Info ----------------
void print_os_info() {
#if defined(_WIN32) || defined(_WIN64)
    printf("OS: Windows\n");
#else
    struct utsname unameData;
    if (uname(&unameData) == 0) {
        printf("OS: %s %s (%s)\n", unameData.sysname, unameData.release, unameData.machine);
    } else {
        printf("OS: Unknown (uname failed)\n");
    }
#endif
}

// ---------------- CPU Info ----------------
void print_cpu_info() {
#if defined(_WIN32) || defined(_WIN64)
    SYSTEM_INFO sysinfo;
    GetSystemInfo(&sysinfo);
    printf("CPU Cores: %u\n", sysinfo.dwNumberOfProcessors);
#else
    long nprocs = sysconf(_SC_NPROCESSORS_ONLN);
    if (nprocs > 0) {
        printf("CPU Cores: %ld\n", nprocs);
    } else {
        printf("CPU Cores: Unknown\n");
    }
#endif
}

// ---------------- Memory Info ----------------
void print_memory_info() {
#if defined(_WIN32) || defined(_WIN64)
    MEMORYSTATUSEX statex;
    statex.dwLength = sizeof(statex);
    if (GlobalMemoryStatusEx(&statex)) {
        printf("Memory: %llu MB total, %llu MB free\n",
            statex.ullTotalPhys / (1024*1024),
            statex.ullAvailPhys / (1024*1024));
    } else {
        printf("Memory: Unknown\n");
    }
#else
    long pages = sysconf(_SC_PHYS_PAGES);
    long page_size = sysconf(_SC_PAGE_SIZE);
    long avail = sysconf(_SC_AVPHYS_PAGES);

    if (pages > 0 && page_size > 0) {
        long total_mb = (pages * page_size) / (1024*1024);
        long free_mb = (avail * page_size) / (1024*1024);
        printf("Memory: %ld MB total, %ld MB free\n", total_mb, free_mb);
    } else {
        printf("Memory: Unknown\n");
    }
#endif
}

// ---------------- Disk Info ----------------
void print_disk_info(const char *path) {
#if defined(_WIN32) || defined(_WIN64)
    ULARGE_INTEGER freeBytesAvailable, totalBytes, totalFree;
    if (GetDiskFreeSpaceEx(path, &freeBytesAvailable, &totalBytes, &totalFree)) {
        printf("Disk (%s): %llu GB total, %llu GB free\n",
            path,
            (unsigned long long)(totalBytes.QuadPart / (1024*1024*1024)),
            (unsigned long long)(totalFree.QuadPart / (1024*1024*1024)));
    } else {
        printf("Disk (%s): Unknown\n", path);
    }
#else
    struct statvfs stat;
    if (statvfs(path, &stat) == 0) {
        unsigned long long total = (unsigned long long)stat.f_blocks * stat.f_frsize;
        unsigned long long free  = (unsigned long long)stat.f_bfree  * stat.f_frsize;
        printf("Disk (%s): %llu GB total, %llu GB free\n",
            path,
            total / (1024*1024*1024),
            free / (1024*1024*1024));
    } else {
        printf("Disk (%s): Unknown\n", path);
    }
#endif
}

// ---------------- Main ----------------
int main(int argc, char *argv[]) {
    printf("=== Radiant System Diagnostics ===\n");

    print_os_info();
    print_cpu_info();
    print_memory_info();

#if defined(_WIN32) || defined(_WIN64)
    print_disk_info("C:\\");
#else
    print_disk_info("/");
#endif

    printf("=== Diagnostics Complete ===\n");
    return 0;
}
