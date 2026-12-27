# coding=utf-8
# 用matplotlib模块绘制函数图像
import matplotlib.pyplot as plt
plt.rcParams['axes.unicode_minus'] = False


def printFunction(*functions, title='', x_name='', y_name='', marker='', file_path='', show=True):
    """
    将多个Function对象打印到同一画布中

    :param functions: 若干个Function对象，每个Function的name属性将被作为其label
    :param title: 标题
    :param x_name: x轴名称
    :param y_name: y轴名称
    :param marker: 坐标点标志
    :return: None
    """
    fig = plt.figure()
    ax = fig.add_subplot(111)
    ax.set(title=title, xlabel=x_name, ylabel=y_name)  # 初始化坐标系
    for function in functions:
        ax.plot([val[0] for val in function.val], [val[1] for val in function.val], linewidth=1, label=function.name, marker=marker)  # 绘制函数
    ax.legend()
    if show:
        plt.show()
    if file_path:
        plt.savefig(file_path)


def printFunction_subplot(*functions, marker='', file_path='', show=True):
    """
    将多个Function对象打印到同一画布中

    :param functions: 若干个Function对象，每个Function的name属性将被作为其label
    :param title: 标题
    :param x_name: x轴名称
    :param y_name: y轴名称
    :param marker: 坐标点标志
    :return: None
    """
    num = len(functions)
    row = int(num ** (1 / 2))
    col = (num + row - 1) // row
    fig = plt.figure(figsize=(6 * col, 5 * row))

    for i in range(len(functions)):
        if isinstance(functions[i], list):
            function = functions[i]
            ax = fig.add_subplot(row * 100 + col * 10 + i + 1)
            ax.set(title=function[0].name, xlabel=function[0].x_name, ylabel=function[0].y_name)  # 初始化坐标系
            for _function in function:
                ax.plot([val[0] for val in _function.val], [val[1] for val in _function.val], linewidth=1, label=_function.name, marker=marker)  # 绘制函数
            ax.legend()
        else:
            function = functions[i]
            ax = fig.add_subplot(row * 100 + col * 10 + i + 1)
            ax.set(title=function.name, xlabel=function.x_name, ylabel=function.y_name)  # 初始化坐标系
            ax.plot([val[0] for val in function.val], [val[1] for val in function.val], linewidth=1, label=function.name, marker=marker)  # 绘制函数
            ax.legend()
    if show:
        plt.show()
    if file_path:
        plt.savefig(file_path)
