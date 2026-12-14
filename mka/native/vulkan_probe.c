/* Android ARM64 Vulkan capability probe. Not a game renderer. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <vulkan/vulkan.h>

int main(void) {
    VkApplicationInfo app = { .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
        .pApplicationName = "MKA Android probe", .apiVersion = VK_API_VERSION_1_0 };
    VkInstanceCreateInfo ci = { .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .pApplicationInfo = &app };
    VkInstance instance = VK_NULL_HANDLE;
    VkResult rc = vkCreateInstance(&ci, NULL, &instance);
    if (rc != VK_SUCCESS) { fprintf(stderr, "vkCreateInstance: %d\n", rc); return 1; }
    uint32_t n = 0;
    rc = vkEnumeratePhysicalDevices(instance, &n, NULL);
    if (rc != VK_SUCCESS || !n) { vkDestroyInstance(instance, NULL); return 2; }
    VkPhysicalDevice *devices = calloc(n, sizeof(*devices));
    if (!devices) { vkDestroyInstance(instance, NULL); return 3; }
    rc = vkEnumeratePhysicalDevices(instance, &n, devices);
    if (rc != VK_SUCCESS) { free(devices); vkDestroyInstance(instance, NULL); return 4; }
    int graphics = 0;
    for (uint32_t i = 0; i < n; ++i) {
        VkPhysicalDeviceProperties p;
        vkGetPhysicalDeviceProperties(devices[i], &p);
        printf("GPU: %s; Vulkan %u.%u.%u; max texture: %u\n", p.deviceName,
            VK_VERSION_MAJOR(p.apiVersion), VK_VERSION_MINOR(p.apiVersion),
            VK_VERSION_PATCH(p.apiVersion), p.limits.maxImageDimension2D);
        uint32_t q = 0;
        vkGetPhysicalDeviceQueueFamilyProperties(devices[i], &q, NULL);
        if (!q) continue;
        VkQueueFamilyProperties *families = calloc(q, sizeof(*families));
        if (!families) continue;
        vkGetPhysicalDeviceQueueFamilyProperties(devices[i], &q, families);
        for (uint32_t j = 0; j < q; ++j)
            if (families[j].queueCount && (families[j].queueFlags & VK_QUEUE_GRAPHICS_BIT)) {
                printf("Graphics queue family: %u\n", j);
                graphics = 1;
            }
        free(families);
    }
    free(devices);
    vkDestroyInstance(instance, NULL);
    return graphics ? 0 : 5;
}
